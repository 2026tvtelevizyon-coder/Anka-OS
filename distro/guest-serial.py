#!/usr/bin/env python3
"""Konuk sisteme seri konsoldan baglanip komut calistirir (expect benzeri).

Anka ISO'nun ttyS0 konsoluna baglanir, otomatik giris yapar (anka/anka),
verilen komutlari calistirir ve ciktiyi ekrana basar.  Boylece ekran
goruntusunun neden bos oldugu gibi sorular makine tarafindan yanitlanir.

Kullanim:
    python3 guest-serial.py --socket /tmp/ser.sock --commands-file probe.cmds
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import time

PROMPT_CANDIDATES = (b"login:", b"anka login:")
END_MARK = "__KOMUT_SONU__"


class SerialGuest:
    def __init__(self, path: str, timeout: float = 120.0) -> None:
        self.path = path
        self.timeout = timeout
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(5)
        self.buffer = b""
        self.transcript = b""

    def connect(self, deadline: float) -> bool:
        while time.time() < deadline:
            try:
                self.sock.connect(self.path)
                return True
            except (FileNotFoundError, ConnectionRefusedError, OSError):
                time.sleep(1)
        return False

    def _read(self) -> bytes:
        try:
            chunk = self.sock.recv(65536)
        except socket.timeout:
            return b""
        if chunk:
            self.buffer += chunk
            self.transcript += chunk
        return chunk

    def wait_for(self, needles, deadline: float) -> bool:
        while time.time() < deadline:
            if any(n in self.buffer for n in needles):
                return True
            if not self._read() and not self.buffer:
                continue
        return False

    def send(self, text: str) -> None:
        self.sock.sendall(text.encode() + b"\n")
        self.buffer = b""

    def login(self, user: str = "anka", password: str = "anka", timeout: float = 600) -> bool:
        deadline = time.time() + timeout
        if not self.wait_for(PROMPT_CANDIDATES, deadline):
            return False
        self.send(user)
        if self.wait_for((b"Password:", b"password:"), time.time() + 30):
            self.send(password)
        return self.wait_for((b"$", b"#"), time.time() + 30)

    def run(self, command: str, timeout: float = 45) -> str:
        """Komutu calistirir, ciktiyi (kabaca) dondurur."""
        self.buffer = b""
        self.sock.sendall(f"echo {END_MARK}; {command}; echo {END_MARK}\n".encode())
        deadline = time.time() + timeout
        data = b""
        while time.time() < deadline:
            if not self._read():
                if data.count(END_MARK.encode()) >= 2:
                    break
                continue
            data += self.buffer
            self.buffer = b""
            if data.count(END_MARK.encode()) >= 2:
                break
        text = data.decode("utf-8", errors="replace")
        parts = text.split(END_MARK)
        return (parts[1] if len(parts) > 1 else text).strip(" \r\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", required=True)
    parser.add_argument("--commands-file", required=True)
    parser.add_argument("--boot-timeout", type=float, default=900)
    parser.add_argument("--transcript", default="")
    args = parser.parse_args()

    with open(args.commands_file, encoding="utf-8") as fh:
        commands = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

    guest = SerialGuest(args.socket)
    deadline = time.time() + 60
    if not guest.connect(deadline):
        print(f"seri sokete baglanilamadi: {args.socket}", file=sys.stderr)
        return 1

    if not guest.login(timeout=args.boot_timeout):
        print("seri konsolda oturum acilamadi (zaman asimi)", file=sys.stderr)
        if args.transcript:
            with open(args.transcript, "wb") as fh:
                fh.write(guest.transcript)
        return 2

    print("oturum acildi, komutlar calistiriliyor\n")
    output_lines = []
    for command in commands:
        result = guest.run(command)
        print(f"$ {command}")
        print(result if result else "  (cikti yok)")
        print()
        output_lines.append(f"$ {command}\n{result}")

    if args.transcript:
        with open(args.transcript, "wb") as fh:
            fh.write(guest.transcript)

    # tek satirlik ozet (GitHub Actions bildirimi icin)
    summary = " | ".join(line.replace("\n", " ")[:120] for line in output_lines[:6])
    print(f"::notice title=Konuk Tanı::{summary[:900]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
