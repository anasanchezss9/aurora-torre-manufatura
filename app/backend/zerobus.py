"""Coletor de borda → Zerobus Ingest → tabela Delta bronze.

Em ZEROBUS_MODE=mock (desenvolvimento local) nada sai da máquina: as leituras só são contadas.
No Databricks Apps o stream autentica com o service principal do próprio app (DATABRICKS_CLIENT_ID/SECRET),
que precisa de MODIFY e SELECT concedidos diretamente na tabela bronze (grant herdado do schema não vale).
"""
import collections
import json
import os
import queue
import threading
import time

try:
    from zerobus.sdk.shared import AckCallback, RecordType, StreamConfigurationOptions, TableProperties
    from zerobus.sdk.sync import ZerobusSdk
except ImportError:  # modo mock não precisa da SDK
    AckCallback = object  # type: ignore

TABELA = os.environ.get("ZEROBUS_TARGET_TABLE") or os.environ["SCHEMA_FQ"] + ".bronze_telemetria_planta"


class Coletor:
    def __init__(self):
        self.mock = os.environ.get("ZEROBUS_MODE", "mock").lower() != "real"
        self.fila: queue.Queue = queue.Queue(maxsize=200_000)
        self.enviados = self.acks = self.erros = self.descartados = 0
        self.ultimo_erro: str | None = None
        self.stream_vivo = False
        self._lat = collections.deque(maxlen=200)
        self._taxa = collections.deque(maxlen=40)
        self._lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True, name="zerobus").start()
        threading.Thread(target=self._amostrar, daemon=True, name="zerobus-taxa").start()

    def enviar(self, linhas: list[dict]):
        for r in linhas:
            try:
                self.fila.put_nowait(r)
            except queue.Full:
                self.descartados += 1

    def _abrir(self):
        host = "https://" + os.environ["DATABRICKS_HOST"].replace("https://", "").rstrip("/")
        sdk = ZerobusSdk(os.environ["ZEROBUS_SERVER_ENDPOINT"], host)
        coletor = self

        class _Ack(AckCallback):
            def on_ack(self, offset: int) -> None:
                with coletor._lock:
                    coletor.acks += 1

            def on_error(self, offset: int, message: str) -> None:
                with coletor._lock:
                    coletor.erros += 1
                    coletor.ultimo_erro = message

        opts = StreamConfigurationOptions(record_type=RecordType.JSON, ack_callback=_Ack())
        return sdk.create_stream(os.environ["DATABRICKS_CLIENT_ID"], os.environ["DATABRICKS_CLIENT_SECRET"], TableProperties(TABELA), opts)

    def _lote(self) -> list[dict]:
        try:
            lote = [self.fila.get(timeout=0.5)]
        except queue.Empty:
            return []
        while len(lote) < 2000:
            try:
                lote.append(self.fila.get_nowait())
            except queue.Empty:
                break
        return lote

    def _loop(self):
        stream, espera = None, 1.0
        while True:
            lote = self._lote()
            if not lote:
                continue
            if self.mock:
                with self._lock:
                    self.enviados += len(lote)
                    self.acks += 1
                    self._lat.append(0.0)
                continue
            try:
                if stream is None:
                    stream = self._abrir()
                    self.stream_vivo, espera = True, 1.0
                t0 = time.time()
                stream.ingest_records_nowait([json.dumps(r, ensure_ascii=False) for r in lote])
                stream.flush()
                with self._lock:
                    self.enviados += len(lote)
                    self._lat.append((time.time() - t0) * 1000)
            except Exception as e:  # noqa: BLE001
                with self._lock:
                    self.erros += 1
                    self.ultimo_erro = str(e)[:300]
                self.stream_vivo = False
                try:
                    stream and stream.close()
                except Exception:  # noqa: BLE001
                    pass
                stream = None
                time.sleep(espera)
                espera = min(espera * 2, 30)

    def _amostrar(self):
        while True:
            self._taxa.append((time.time(), self.enviados))
            time.sleep(1)

    def estado(self) -> dict:
        t = list(self._taxa)
        eps = (t[-1][1] - t[-6][1]) / (t[-1][0] - t[-6][0]) if len(t) >= 6 else 0.0
        lat = sorted(self._lat)
        return {
            "modo": "mock" if self.mock else "zerobus",
            "tabela": TABELA,
            "enviados": self.enviados,
            "acks": self.acks,
            "erros": self.erros,
            "fila": self.fila.qsize(),
            "leituras_por_s": round(eps, 1),
            "latencia_envio_ms": round(lat[len(lat) // 2], 0) if lat else None,
            "stream_vivo": self.stream_vivo or self.mock,
            "ultimo_erro": self.ultimo_erro,
        }
