import os
import time
import threading
from pymodbus.client import ModbusTcpClient
from pymodbus.server import StartTcpServer
from pymodbus.datastore import ModbusSequentialDataBlock, ModbusSlaveContext, ModbusServerContext

SPEED_THRESHOLD = int(os.getenv("SPEED_THRESHOLD", "80"))
PLC_HOST = os.getenv("PLC_HOST", "172.28.0.30")
PLC_PORT = int(os.getenv("PLC_PORT", "502"))
PLC_REGISTER = 0
EVC_HOST = "0.0.0.0"
EVC_PORT = int(os.getenv("EVC_PORT", "15020"))


if __name__ == "__main__":
    store = ModbusSlaveContext(
        hr=ModbusSequentialDataBlock(0, [0] * 100)
    )
    context = ModbusServerContext(slaves=store, single=True)

    def run_server():
        StartTcpServer(context=context, address=(EVC_HOST, EVC_PORT))

    threading.Thread(target=run_server, daemon=True).start()

    print(f"EVC Modbus TCP server listening on {EVC_HOST}:{EVC_PORT}", flush=True)
    print(f"Threshold: {SPEED_THRESHOLD}", flush=True)

    last_speed = 0
    while True:
        speed = int(context[0].getValues(3, 0, 1)[0])
        if speed != last_speed:
            print(f"Received speed command: {speed}", flush=True)
            if speed > SPEED_THRESHOLD:
                print("Rejected: above threshold", flush=True)
            else:
                client = ModbusTcpClient(PLC_HOST, port=PLC_PORT)
                if client.connect():
                    result = client.write_register(PLC_REGISTER, speed)
                    client.close()
                    if result.isError():
                        print("Modbus write failed", flush=True)
                    else:
                        print("Accepted and written to PLC", flush=True)
                else:
                    print("PLC unavailable", flush=True)
            last_speed = speed
        time.sleep(1)
