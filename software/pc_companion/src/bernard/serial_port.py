"""Serial port opening, at any rate.

The boards talk at 250000 baud (exact at 16 MHz). pyserial 3.5 fails on
Linux for rates without a Bxxx constant: the port is then opened at 9600
and set to the exact rate with termios2 / BOTHER, like `stty` does.
"""
import errno
import sys

import serial


def open_port(path, baudrate=250000, timeout=0.05):
    try:
        return serial.Serial(path, baudrate, timeout=timeout)
    except _termios_error() as error:
        if not sys.platform.startswith("linux") or error.args[0] != errno.EINVAL:
            raise
    port = serial.Serial(path, 9600, timeout=timeout)
    _set_custom_baudrate(port.fd, baudrate)
    return port


CH340_VID = 0x1A86  # the main board's USB chip


def usb_ports():
    """The USB serial ports, the main board's CH340 first: [{path, description, robot}]."""
    from serial.tools import list_ports

    ports = [dict(path=p.device, description=p.description or "", robot=p.vid == CH340_VID)
             for p in list_ports.comports() if p.vid is not None]
    return sorted(ports, key=lambda p: (not p["robot"], p["path"]))


def _termios_error():
    try:
        import termios
        return termios.error
    except ImportError:  # Windows: no workaround needed
        return ()


def _set_custom_baudrate(fd, baudrate):
    import array
    import fcntl

    tcgets2, tcsets2 = 0x802C542A, 0x402C542B  # struct termios2 ioctls (asm-generic)
    bother, cbaud = 0o010000, 0o010017
    attrs = array.array("i", [0] * 64)
    fcntl.ioctl(fd, tcgets2, attrs)
    attrs[2] = (attrs[2] & ~cbaud) | bother  # c_cflag
    attrs[9] = attrs[10] = baudrate  # c_ispeed, c_ospeed
    fcntl.ioctl(fd, tcsets2, attrs)
