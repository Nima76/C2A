import os
import socket
import threading

from pymodbus.server import StartTcpServer
from pymodbus.datastore import ModbusSequentialDataBlock, ModbusSlaveContext, ModbusServerContext

PLC_HOST = "0.0.0.0"
PLC_PORT = 502

PLC_ALLOW_ANY_CLIENT = os.getenv("PLC_ALLOW_ANY_CLIENT", "1") == "1"
PLC_ALLOWED_CLIENT_IP = os.getenv("PLC_ALLOWED_CLIENT_IP", "172.28.0.20")

INTERNAL_MODBUS_HOST = "127.0.0.1"
INTERNAL_MODBUS_PORT = 1502


class LoggingDataBlock(ModbusSequentialDataBlock):
    def setValues(self, address, values):
        super().setValues(address, values)
        # Very simple "PLC log" on every write
        if isinstance(values, list):
            if len(values) == 1:
                print(f"PLC WRITE hr[{address}] = {values[0]}", flush=True)
            else:
                print(f"PLC WRITE hr[{address}..{address + len(values) - 1}] = {values}", flush=True)
        else:
            print(f"PLC WRITE hr[{address}] = {values}", flush=True)

# Simple holding register with 100 values
store = ModbusSlaveContext(
    hr=LoggingDataBlock(0, [0] * 100)
)
context = ModbusServerContext(slaves=store, single=True)

def _pipe(src: socket.socket, dst: socket.socket):
    try:
        while True:
            data = src.recv(4096)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass
    finally:
        try:
            src.close()
        except Exception:
            pass
        try:
            dst.close()
        except Exception:
            pass


def run_proxy():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((PLC_HOST, PLC_PORT))
        s.listen(50)
        print(
            f"PLC proxy listening on {PLC_HOST}:{PLC_PORT} (allow_any={PLC_ALLOW_ANY_CLIENT}, allowed_ip={PLC_ALLOWED_CLIENT_IP})",
            flush=True,
        )
        while True:
            client_sock, (client_ip, client_port) = s.accept()
            if (not PLC_ALLOW_ANY_CLIENT) and (client_ip != PLC_ALLOWED_CLIENT_IP):
                print(f"PLC REJECT {client_ip}:{client_port}", flush=True)
                client_sock.close()
                continue

            upstream = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                upstream.connect((INTERNAL_MODBUS_HOST, INTERNAL_MODBUS_PORT))
            except Exception:
                print("PLC internal Modbus server unavailable", flush=True)
                client_sock.close()
                upstream.close()
                continue

            threading.Thread(target=_pipe, args=(client_sock, upstream), daemon=True).start()
            threading.Thread(target=_pipe, args=(upstream, client_sock), daemon=True).start()


def run_internal_modbus_server():
    print(
        f"PLC internal Modbus TCP server listening on {INTERNAL_MODBUS_HOST}:{INTERNAL_MODBUS_PORT}",
        flush=True,
    )
    StartTcpServer(context=context, address=(INTERNAL_MODBUS_HOST, INTERNAL_MODBUS_PORT))


if __name__ == "__main__":
    threading.Thread(target=run_proxy, daemon=True).start()
    run_internal_modbus_server()
