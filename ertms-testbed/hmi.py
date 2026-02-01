import os
import sys
from pymodbus.client import ModbusTcpClient

EVC_HOST = os.getenv("EVC_HOST", "172.28.0.20")
EVC_PORT = int(os.getenv("EVC_PORT", "15020"))
EVC_REGISTER = 0


def set_speed(speed):
    client = ModbusTcpClient(EVC_HOST, port=EVC_PORT)
    if not client.connect():
        raise RuntimeError("EVC unavailable")
    try:
        result = client.write_register(EVC_REGISTER, speed)
        if result.isError():
            raise RuntimeError("Modbus write failed")
        return True
    finally:
        client.close()


def main():
    print("HMI ready. Enter speed value, or 'q' to quit.")
    while True:
        raw = input("Speed> ").strip()
        if raw.lower() in {"q", "quit", "exit"}:
            sys.exit(0)
        if not raw.isdigit():
            print("Please enter a positive integer.")
            continue
        speed = int(raw)
        try:
            set_speed(speed)
            print("Command sent.")
        except Exception as e:
            print(f"Error sending command: {e}")


if __name__ == "__main__":
    main()
