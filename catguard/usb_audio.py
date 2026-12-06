"""Userspace USB Audio Class 1.0 (UAC1) speaker player via libusb-1.0.

Allows CatGuard to play deterrent sounds directly to standard USB speakers
(such as the Honkyob H002 / Jieli 3654:4755) on embedded Linux systems like
the M5Stack LLM630 Compute Kit whose stock kernel omits `snd-usb-audio.ko`,
with zero kernel rebuilds or extra dependencies beyond `libusb-1.0.so.0`.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import logging
import struct
import threading
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

# USB / UAC 1.0 constants
USB_CLASS_AUDIO = 0x01
USB_SUBCLASS_AUDIOCONTROL = 0x01
USB_SUBCLASS_AUDIOSTREAMING = 0x02
USB_DT_CS_INTERFACE = 0x24
UAC_AC_FEATURE_UNIT = 0x06
UAC_AS_FORMAT_TYPE = 0x02

LIBUSB_TRANSFER_TYPE_ISOCHRONOUS = 1
LIBUSB_ENDPOINT_DIR_MASK = 0x80
LIBUSB_TRANSFER_TYPE_MASK = 0x03

# UAC 1.0 requests
UAC_SET_CUR = 0x01
UAC_GET_MAX = 0x83
UAC_FU_MUTE = 0x01
UAC_FU_VOLUME = 0x02
UAC_EP_SAMPLING_FREQ_CONTROL = 0x01


# ---------------------------------------------------------------------------
# Exact 64-bit Linux LP64 libusb-1.0 ABI structures (verified on x86_64/aarch64)
# ---------------------------------------------------------------------------
class _LibusbDeviceDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("bcdUSB", ctypes.c_uint16),
        ("bDeviceClass", ctypes.c_uint8),
        ("bDeviceSubClass", ctypes.c_uint8),
        ("bDeviceProtocol", ctypes.c_uint8),
        ("bMaxPacketSize0", ctypes.c_uint8),
        ("idVendor", ctypes.c_uint16),
        ("idProduct", ctypes.c_uint16),
        ("bcdDevice", ctypes.c_uint16),
        ("iManufacturer", ctypes.c_uint8),
        ("iProduct", ctypes.c_uint8),
        ("iSerialNumber", ctypes.c_uint8),
        ("bNumConfigurations", ctypes.c_uint8),
    ]


class _LibusbEndpointDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("bEndpointAddress", ctypes.c_uint8),
        ("bmAttributes", ctypes.c_uint8),
        ("wMaxPacketSize", ctypes.c_uint16),
        ("bInterval", ctypes.c_uint8),
        ("bRefresh", ctypes.c_uint8),
        ("bSynchAddress", ctypes.c_uint8),
        ("extra", ctypes.POINTER(ctypes.c_uint8)),
        ("extra_length", ctypes.c_int),
    ]


class _LibusbInterfaceDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("bInterfaceNumber", ctypes.c_uint8),
        ("bAlternateSetting", ctypes.c_uint8),
        ("bNumEndpoints", ctypes.c_uint8),
        ("bInterfaceClass", ctypes.c_uint8),
        ("bInterfaceSubClass", ctypes.c_uint8),
        ("bInterfaceProtocol", ctypes.c_uint8),
        ("iInterface", ctypes.c_uint8),
        ("endpoint", ctypes.POINTER(_LibusbEndpointDescriptor)),
        ("extra", ctypes.POINTER(ctypes.c_uint8)),
        ("extra_length", ctypes.c_int),
    ]


class _LibusbInterface(ctypes.Structure):
    _fields_ = [
        ("altsetting", ctypes.POINTER(_LibusbInterfaceDescriptor)),
        ("num_altsetting", ctypes.c_int),
    ]


class _LibusbConfigDescriptor(ctypes.Structure):
    _fields_ = [
        ("bLength", ctypes.c_uint8),
        ("bDescriptorType", ctypes.c_uint8),
        ("wTotalLength", ctypes.c_uint16),
        ("bNumInterfaces", ctypes.c_uint8),
        ("bConfigurationValue", ctypes.c_uint8),
        ("iConfiguration", ctypes.c_uint8),
        ("bmAttributes", ctypes.c_uint8),
        ("MaxPower", ctypes.c_uint8),
        ("interface", ctypes.POINTER(_LibusbInterface)),
        ("extra", ctypes.POINTER(ctypes.c_uint8)),
        ("extra_length", ctypes.c_int),
    ]


class _LibusbIsoPacketDescriptor(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_uint32),
        ("actual_length", ctypes.c_uint32),
        ("status", ctypes.c_int),
    ]


_TRANSFER_CB = ctypes.CFUNCTYPE(None, ctypes.c_void_p)


class _LibusbTransferHeader(ctypes.Structure):
    # Matches `struct libusb_transfer` up to `iso_packet_desc` (exact offset 60 on 64-bit Linux).
    _fields_ = [
        ("dev_handle", ctypes.c_void_p),
        ("flags", ctypes.c_uint8),
        ("endpoint", ctypes.c_uint8),
        ("type", ctypes.c_uint8),
        ("timeout", ctypes.c_uint32),
        ("status", ctypes.c_int),
        ("length", ctypes.c_int),
        ("actual_length", ctypes.c_int),
        ("callback", _TRANSFER_CB),
        ("user_data", ctypes.c_void_p),
        ("buffer", ctypes.c_void_p),
        ("num_iso_packets", ctypes.c_int),
    ]


class _Timeval(ctypes.Structure):
    _fields_ = [("tv_sec", ctypes.c_long), ("tv_usec", ctypes.c_long)]


ISO_DESC_OFFSET = _LibusbTransferHeader.num_iso_packets.offset + ctypes.sizeof(ctypes.c_int)  # exact 60 on LP64


@dataclass(frozen=True)
class UsbAudioDeviceInfo:
    vid: int
    pid: int
    ctrl_iface: int
    stream_iface: int
    alt_setting: int
    endpoint: int
    max_packet_size: int
    channels: int
    bits: int
    sample_rate: int
    feature_unit_id: int | None = None

    @property
    def label(self) -> str:
        return f"{self.vid:04x}:{self.pid:04x}"


def _parse_cs_descriptors(extra_ptr: ctypes.POINTER(ctypes.c_uint8), extra_len: int) -> list[bytes]:
    if not extra_ptr or extra_len <= 0:
        return []
    raw = bytes(ctypes.string_at(extra_ptr, extra_len))
    out: list[bytes] = []
    idx = 0
    while idx + 2 <= len(raw):
        dlen = raw[idx]
        if dlen < 2 or idx + dlen > len(raw):
            break
        out.append(raw[idx : idx + dlen])
        idx += dlen
    return out


def parse_uac_format_descriptor(desc: bytes) -> tuple[int, int, list[int]] | None:
    """Parse UAC1 FORMAT_TYPE_I descriptor -> (channels, bits, [sample_rates])."""
    if len(desc) < 11 or desc[1] != USB_DT_CS_INTERFACE or desc[2] != UAC_AS_FORMAT_TYPE:
        return None
    format_type = desc[3]
    if format_type != 1:  # FORMAT_TYPE_I (PCM)
        return None
    channels = desc[4]
    bits = desc[6]
    sam_freq_type = desc[7]
    rates: list[int] = []
    if sam_freq_type == 0 and len(desc) >= 14:
        low = desc[8] | (desc[9] << 8) | (desc[10] << 16)
        high = desc[11] | (desc[12] << 8) | (desc[13] << 16)
        rates = [48000] if low <= 48000 <= high else [high]
    else:
        for i in range(sam_freq_type):
            off = 8 + i * 3
            if off + 3 <= len(desc):
                rates.append(desc[off] | (desc[off + 1] << 8) | (desc[off + 2] << 16))
    return channels, bits, rates


def _load_libusb() -> ctypes.CDLL | None:
    candidates = [
        ctypes.util.find_library("usb-1.0"),
        "libusb-1.0.so.0",
        "/lib/aarch64-linux-gnu/libusb-1.0.so.0",
        "/usr/lib/aarch64-linux-gnu/libusb-1.0.so.0",
        "/lib/x86_64-linux-gnu/libusb-1.0.so.0",
        "/usr/lib/x86_64-linux-gnu/libusb-1.0.so.0",
    ]
    lib = None
    for path in candidates:
        if not path:
            continue
        try:
            lib = ctypes.CDLL(path)
            break
        except OSError:
            continue
    if lib is None:
        return None

    # Declare prototypes so 64-bit pointers are never truncated
    lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    lib.libusb_init.restype = ctypes.c_int
    lib.libusb_exit.argtypes = [ctypes.c_void_p]
    lib.libusb_exit.restype = None

    lib.libusb_get_device_list.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))]
    lib.libusb_get_device_list.restype = ctypes.c_ssize_t
    lib.libusb_free_device_list.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int]
    lib.libusb_free_device_list.restype = None

    lib.libusb_get_device_descriptor.argtypes = [ctypes.c_void_p, ctypes.POINTER(_LibusbDeviceDescriptor)]
    lib.libusb_get_device_descriptor.restype = ctypes.c_int
    lib.libusb_get_active_config_descriptor.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.POINTER(_LibusbConfigDescriptor)),
    ]
    lib.libusb_get_active_config_descriptor.restype = ctypes.c_int
    lib.libusb_free_config_descriptor.argtypes = [ctypes.POINTER(_LibusbConfigDescriptor)]
    lib.libusb_free_config_descriptor.restype = None

    lib.libusb_open.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.libusb_open.restype = ctypes.c_int
    lib.libusb_close.argtypes = [ctypes.c_void_p]
    lib.libusb_close.restype = None

    lib.libusb_kernel_driver_active.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.libusb_kernel_driver_active.restype = ctypes.c_int
    lib.libusb_detach_kernel_driver.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.libusb_detach_kernel_driver.restype = ctypes.c_int
    lib.libusb_claim_interface.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.libusb_claim_interface.restype = ctypes.c_int
    lib.libusb_release_interface.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.libusb_release_interface.restype = ctypes.c_int
    lib.libusb_set_interface_alt_setting.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lib.libusb_set_interface_alt_setting.restype = ctypes.c_int

    lib.libusb_control_transfer.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint8,
        ctypes.c_uint8,
        ctypes.c_uint16,
        ctypes.c_uint16,
        ctypes.c_void_p,
        ctypes.c_uint16,
        ctypes.c_uint32,
    ]
    lib.libusb_control_transfer.restype = ctypes.c_int

    lib.libusb_alloc_transfer.argtypes = [ctypes.c_int]
    lib.libusb_alloc_transfer.restype = ctypes.c_void_p
    lib.libusb_free_transfer.argtypes = [ctypes.c_void_p]
    lib.libusb_free_transfer.restype = None
    lib.libusb_submit_transfer.argtypes = [ctypes.c_void_p]
    lib.libusb_submit_transfer.restype = ctypes.c_int
    lib.libusb_cancel_transfer.argtypes = [ctypes.c_void_p]
    lib.libusb_cancel_transfer.restype = ctypes.c_int
    lib.libusb_handle_events_timeout_completed.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(_Timeval),
        ctypes.POINTER(ctypes.c_int),
    ]
    lib.libusb_handle_events_timeout_completed.restype = ctypes.c_int
    return lib


def prepare_uac_pcm(
    wav_path: Path,
    volume: float = 1.0,
    target_channels: int = 2,
    target_rate: int = 48000,
    lead_silence_ms: int = 40,
    tail_silence_ms: int = 70,
) -> bytes:
    """Load WAV, scale amplitude, resample & match channel count to 16-bit LE PCM."""
    with wave.open(str(wav_path), "rb") as wf:
        src_ch = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        src_rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())

    if sampwidth != 2:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes (expected 16-bit PCM)")

    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32)
    if src_ch > 1:
        samples = samples.reshape(-1, src_ch)
    else:
        samples = samples.reshape(-1, 1)

    # Resample linearly if WAV rate differs from USB speaker native rate
    if src_rate != target_rate and len(samples) > 1:
        n_out = max(1, int(round(len(samples) * target_rate / src_rate)))
        x_old = np.linspace(0.0, 1.0, len(samples), endpoint=False)
        x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
        resampled = np.zeros((n_out, samples.shape[1]), dtype=np.float32)
        for ch in range(samples.shape[1]):
            resampled[:, ch] = np.interp(x_new, x_old, samples[:, ch])
        samples = resampled

    # Convert channels to match speaker (usually stereo 2ch)
    if samples.shape[1] == 1 and target_channels == 2:
        samples = np.repeat(samples, 2, axis=1)
    elif samples.shape[1] > target_channels:
        samples = samples[:, :target_channels]

    vol = max(0.0, min(1.0, float(volume)))
    samples = np.clip(samples * vol, -32768.0, 32767.0).astype("<i2")

    lead = np.zeros((int(target_rate * lead_silence_ms / 1000), target_channels), dtype="<i2")
    tail = np.zeros((int(target_rate * tail_silence_ms / 1000), target_channels), dtype="<i2")
    full = np.vstack([lead, samples, tail])
    return full.tobytes()


class LibusbUacSpeaker:
    """Userspace libusb-1.0 UAC 1.0 Isochronous OUT speaker driver."""

    def __init__(self) -> None:
        self._lib = _load_libusb()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._cached_info: UsbAudioDeviceInfo | None = None

    @property
    def available(self) -> bool:
        return self._lib is not None

    def discover(self) -> UsbAudioDeviceInfo | None:
        if self._lib is None:
            return None
        ctx = ctypes.c_void_p()
        if self._lib.libusb_init(ctypes.byref(ctx)) != 0:
            return None
        try:
            info, _ = self._find_device_in_ctx(ctx)
            self._cached_info = info
            return info
        finally:
            self._lib.libusb_exit(ctx)

    def _find_device_in_ctx(self, ctx: ctypes.c_void_p) -> tuple[UsbAudioDeviceInfo | None, ctypes.c_void_p | None]:
        assert self._lib is not None
        dev_list = ctypes.POINTER(ctypes.c_void_p)()
        count = self._lib.libusb_get_device_list(ctx, ctypes.byref(dev_list))
        if count < 0:
            return None, None

        found_info: UsbAudioDeviceInfo | None = None
        found_dev: ctypes.c_void_p | None = None
        try:
            for i in range(count):
                dev = dev_list[i]
                dd = _LibusbDeviceDescriptor()
                if self._lib.libusb_get_device_descriptor(dev, ctypes.byref(dd)) != 0:
                    continue
                cfg_ptr = ctypes.POINTER(_LibusbConfigDescriptor)()
                if self._lib.libusb_get_active_config_descriptor(dev, ctypes.byref(cfg_ptr)) != 0:
                    continue
                try:
                    info = self._inspect_config(dd.idVendor, dd.idProduct, cfg_ptr.contents)
                finally:
                    self._lib.libusb_free_config_descriptor(cfg_ptr)
                if info is not None:
                    found_info = info
                    found_dev = dev
                    break
            if found_info is not None and found_dev is not None:
                # Open while list is still valid; caller will close handle
                handle = ctypes.c_void_p()
                if self._lib.libusb_open(found_dev, ctypes.byref(handle)) == 0:
                    return found_info, handle
                return found_info, None
            return None, None
        finally:
            self._lib.libusb_free_device_list(dev_list, 1)

    def _inspect_config(self, vid: int, pid: int, cfg: _LibusbConfigDescriptor) -> UsbAudioDeviceInfo | None:
        ctrl_iface: int | None = None
        feature_unit_id: int | None = None
        best_stream: tuple[int, int, int, int, int, int, int] | None = None

        for i in range(cfg.bNumInterfaces):
            iface = cfg.interface[i]
            for a in range(iface.num_altsetting):
                alt = iface.altsetting[a]
                if alt.bInterfaceClass != USB_CLASS_AUDIO:
                    continue
                if alt.bInterfaceSubClass == USB_SUBCLASS_AUDIOCONTROL:
                    ctrl_iface = alt.bInterfaceNumber
                    for desc in _parse_cs_descriptors(alt.extra, alt.extra_length):
                        if len(desc) >= 4 and desc[1] == USB_DT_CS_INTERFACE and desc[2] == UAC_AC_FEATURE_UNIT:
                            if feature_unit_id is None:
                                feature_unit_id = desc[3]
                elif alt.bInterfaceSubClass == USB_SUBCLASS_AUDIOSTREAMING and alt.bNumEndpoints > 0:
                    # Find Isochronous OUT endpoint
                    out_ep = None
                    for e in range(alt.bNumEndpoints):
                        ep = alt.endpoint[e]
                        is_out = (ep.bEndpointAddress & LIBUSB_ENDPOINT_DIR_MASK) == 0
                        is_iso = (ep.bmAttributes & LIBUSB_TRANSFER_TYPE_MASK) == LIBUSB_TRANSFER_TYPE_ISOCHRONOUS
                        if is_out and is_iso:
                            out_ep = ep
                            break
                    if out_ep is None:
                        continue
                    channels, bits, rate = 2, 16, 48000
                    for desc in _parse_cs_descriptors(alt.extra, alt.extra_length):
                        parsed = parse_uac_format_descriptor(desc)
                        if parsed is not None:
                            ch, b, rates = parsed
                            if b == 16 and rates:
                                channels = ch
                                bits = b
                                rate = 48000 if 48000 in rates else rates[0]
                    if bits == 16:
                        max_pkt = out_ep.wMaxPacketSize & 0x07FF
                        cand = (
                            alt.bInterfaceNumber,
                            alt.bAlternateSetting,
                            out_ep.bEndpointAddress,
                            max_pkt,
                            channels,
                            bits,
                            rate,
                        )
                        # Prefer 48 kHz stereo 16-bit
                        if best_stream is None or (rate == 48000 and channels == 2):
                            best_stream = cand

        if best_stream is None:
            return None

        stream_iface, alt_setting, ep_addr, max_pkt, channels, bits, rate = best_stream
        return UsbAudioDeviceInfo(
            vid=vid,
            pid=pid,
            ctrl_iface=ctrl_iface if ctrl_iface is not None else 0,
            stream_iface=stream_iface,
            alt_setting=alt_setting,
            endpoint=ep_addr,
            max_packet_size=max_pkt,
            channels=channels,
            bits=bits,
            sample_rate=rate,
            feature_unit_id=feature_unit_id,
        )

    def _configure_uac_controls(self, handle: ctypes.c_void_p, info: UsbAudioDeviceInfo) -> None:
        """Best-effort UAC1 unmute + max hardware volume + sample rate setup."""
        assert self._lib is not None
        if info.feature_unit_id is not None:
            w_index = (info.feature_unit_id << 8) | (info.ctrl_iface & 0xFF)
            # Unmute master + L/R channels
            mute_buf = (ctypes.c_uint8 * 1)(0)
            for ch in (0, 1, 2):
                self._lib.libusb_control_transfer(
                    handle, 0x21, UAC_SET_CUR, (UAC_FU_MUTE << 8) | ch, w_index, mute_buf, 1, 200
                )
            # Set volume to device's reported MAX (fallback 0 dB = 0x0000)
            for ch in (0, 1, 2):
                vol_buf = (ctypes.c_uint8 * 2)(0, 0)
                rc = self._lib.libusb_control_transfer(
                    handle, 0xA1, UAC_GET_MAX, (UAC_FU_VOLUME << 8) | ch, w_index, vol_buf, 2, 200
                )
                if rc != 2:
                    vol_buf[0], vol_buf[1] = 0x00, 0x00
                self._lib.libusb_control_transfer(
                    handle, 0x21, UAC_SET_CUR, (UAC_FU_VOLUME << 8) | ch, w_index, vol_buf, 2, 200
                )

        # Best-effort endpoint sampling frequency SET_CUR (3-byte LE)
        freq = struct.pack("<I", info.sample_rate)[:3]
        freq_buf = (ctypes.c_uint8 * 3)(freq[0], freq[1], freq[2])
        self._lib.libusb_control_transfer(
            handle, 0x22, UAC_SET_CUR, UAC_EP_SAMPLING_FREQ_CONTROL << 8, info.endpoint, freq_buf, 3, 200
        )

    def stop(self) -> None:
        self._stop_event.set()

    def play_wav(self, wav_path: Path, volume: float = 0.9) -> bool:
        """Play a WAV file synchronously over USB Isochronous OUT. Returns True on success."""
        if self._lib is None:
            return False

        self._stop_event.clear()
        with self._lock:
            ctx = ctypes.c_void_p()
            if self._lib.libusb_init(ctypes.byref(ctx)) != 0:
                return False
            handle: ctypes.c_void_p | None = None
            claimed_ifaces: list[int] = []
            info: UsbAudioDeviceInfo | None = None
            try:
                info, handle = self._find_device_in_ctx(ctx)
                if info is None or handle is None:
                    self._cached_info = None
                    return False
                self._cached_info = info

                # Claim AudioControl (best-effort) and AudioStreaming (required)
                for iface_num, required in ((info.ctrl_iface, False), (info.stream_iface, True)):
                    if iface_num in claimed_ifaces:
                        continue
                    if self._lib.libusb_kernel_driver_active(handle, iface_num) == 1:
                        self._lib.libusb_detach_kernel_driver(handle, iface_num)
                    rc = self._lib.libusb_claim_interface(handle, iface_num)
                    if rc == 0:
                        claimed_ifaces.append(iface_num)
                    elif required:
                        logger.warning("libusb failed to claim USB audio interface %d (rc=%d)", iface_num, rc)
                        return False

                rc = self._lib.libusb_set_interface_alt_setting(handle, info.stream_iface, info.alt_setting)
                if rc != 0:
                    logger.warning(
                        "libusb failed to set altsetting %d on interface %d (rc=%d)",
                        info.alt_setting,
                        info.stream_iface,
                        rc,
                    )
                    return False

                self._configure_uac_controls(handle, info)

                pcm = prepare_uac_pcm(
                    wav_path,
                    volume=volume,
                    target_channels=info.channels,
                    target_rate=info.sample_rate,
                )
                return self._stream_iso_pcm(ctx, handle, info, pcm)
            except Exception as exc:
                logger.warning("USB audio playback error: %s", exc)
                return False
            finally:
                if handle is not None:
                    if info is not None and info.stream_iface in claimed_ifaces:
                        try:
                            self._lib.libusb_set_interface_alt_setting(handle, info.stream_iface, 0)
                        except Exception:
                            pass
                    for iface_num in reversed(claimed_ifaces):
                        try:
                            self._lib.libusb_release_interface(handle, iface_num)
                        except Exception:
                            pass
                    try:
                        self._lib.libusb_close(handle)
                    except Exception:
                        pass
                self._lib.libusb_exit(ctx)

    def _stream_iso_pcm(
        self,
        ctx: ctypes.c_void_p,
        handle: ctypes.c_void_p,
        info: UsbAudioDeviceInfo,
        pcm: bytes,
    ) -> bool:
        assert self._lib is not None
        frame_bytes = info.channels * (info.bits // 8)
        pkt_bytes = min(info.max_packet_size, (info.sample_rate * frame_bytes) // 1000)
        if pkt_bytes <= 0:
            return False

        pkts_per_xfer = 16  # 16 ms per transfer
        num_xfers = 4       # 64 ms pipelined in flight for zero-underrun audio
        chunk_size = pkt_bytes * pkts_per_xfer

        # Pad PCM cleanly to an integer multiple of pkt_bytes
        rem = len(pcm) % pkt_bytes
        if rem:
            pcm += b"\x00" * (pkt_bytes - rem)

        state = {
            "offset": 0,
            "in_flight": 0,
            "submitted_any": False,
        }
        buffers: dict[int, ctypes.Array] = {}
        transfers: list[ctypes.c_void_p] = []

        def fill_and_submit(xfer_ptr: int) -> bool:
            if self._stop_event.is_set():
                return False
            off = state["offset"]
            if off >= len(pcm):
                return False
            end = min(len(pcm), off + chunk_size)
            slice_bytes = pcm[off:end]
            state["offset"] = end

            n_pkts = max(1, (len(slice_bytes) + pkt_bytes - 1) // pkt_bytes)
            buf = buffers[xfer_ptr]
            ctypes.memset(buf, 0, chunk_size)
            ctypes.memmove(buf, slice_bytes, len(slice_bytes))

            hdr = _LibusbTransferHeader.from_address(xfer_ptr)
            hdr.dev_handle = handle
            hdr.flags = 0
            hdr.endpoint = info.endpoint
            hdr.type = LIBUSB_TRANSFER_TYPE_ISOCHRONOUS
            hdr.timeout = 1000
            hdr.length = n_pkts * pkt_bytes
            hdr.num_iso_packets = n_pkts
            hdr.buffer = ctypes.addressof(buf)

            iso_arr = (_LibusbIsoPacketDescriptor * n_pkts).from_address(xfer_ptr + ISO_DESC_OFFSET)
            for k in range(n_pkts):
                iso_arr[k].length = pkt_bytes
                iso_arr[k].actual_length = 0
                iso_arr[k].status = 0

            rc = self._lib.libusb_submit_transfer(xfer_ptr)
            if rc != 0:
                logger.warning("libusb_submit_transfer failed (rc=%d)", rc)
                return False
            state["in_flight"] += 1
            state["submitted_any"] = True
            return True

        @_TRANSFER_CB
        def on_complete(xfer_ptr: int) -> None:
            state["in_flight"] = max(0, state["in_flight"] - 1)
            fill_and_submit(xfer_ptr)

        try:
            for _ in range(num_xfers):
                xfer = self._lib.libusb_alloc_transfer(pkts_per_xfer)
                if not xfer:
                    break
                buf = (ctypes.c_uint8 * chunk_size)()
                buffers[xfer] = buf
                hdr = _LibusbTransferHeader.from_address(xfer)
                hdr.callback = on_complete
                hdr.user_data = None
                transfers.append(xfer)

            for xfer in transfers:
                if not fill_and_submit(xfer):
                    break

            tv = _Timeval(0, 50000)  # 50 ms poll slice
            while state["in_flight"] > 0:
                if self._stop_event.is_set():
                    for xfer in transfers:
                        self._lib.libusb_cancel_transfer(xfer)
                self._lib.libusb_handle_events_timeout_completed(ctx, ctypes.byref(tv), None)

            return bool(state["submitted_any"])
        finally:
            for xfer in transfers:
                self._lib.libusb_free_transfer(xfer)


def main() -> None:
    """Quick CLI diagnostic & sound test: `python -m catguard.usb_audio [wav_path]`."""
    import sys
    import tempfile
    from .audio import generate_hiss_wav

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    spk = LibusbUacSpeaker()
    info = spk.discover()
    if info is None:
        print("No USB Audio Class 1.0 speaker found via libusb-1.0.")
        sys.exit(1)
    print(
        f"Found USB speaker {info.label}: ctrl_if={info.ctrl_iface}, stream_if={info.stream_iface} "
        f"(alt={info.alt_setting}), ep=0x{info.endpoint:02x}, max_pkt={info.max_packet_size}B, "
        f"{info.sample_rate}Hz {info.channels}ch {info.bits}bit, feature_unit={info.feature_unit_id}"
    )
    if len(sys.argv) > 1:
        wav = Path(sys.argv[1])
        ok = spk.play_wav(wav, volume=0.9)
    else:
        with tempfile.TemporaryDirectory() as td:
            wav = generate_hiss_wav("air_canister_crack", Path(td) / "test.wav")
            print("Playing test deterrent hiss burst through USB speaker...")
            ok = spk.play_wav(wav, volume=0.9)
    print("Playback OK!" if ok else "Playback FAILED.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
