import atexit
from email.mime import image
import errno
import os
import re
import shutil
import subprocess
import sys
import time
from tkinter import Image
import uuid
from PIL import Image
import draw
import tail

def _portal_request(connection, method, parameters, token, Gio, GLib):
    sender = connection.get_unique_name()[1:].replace(".", "_")
    request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
    loop = GLib.MainLoop()
    response = []
    timed_out = False

    def on_response(*args):
        response.append(args[-1].unpack())
        loop.quit()

    def on_timeout():
        nonlocal timed_out
        timed_out = True
        loop.quit()
        return GLib.SOURCE_REMOVE

    subscription = connection.signal_subscribe(
        "org.freedesktop.portal.Desktop",
        "org.freedesktop.portal.Request",
        "Response",
        request_path,
        None,
        Gio.DBusSignalFlags.NONE,
        on_response,
    )
    timeout_id = GLib.timeout_add_seconds(120, on_timeout)
    try:
        try:
            result = connection.call_sync(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.ScreenCast",
                method,
                parameters,
                GLib.VariantType.new("(o)"),
                Gio.DBusCallFlags.NONE,
                10000,
                None,
            )
        except GLib.Error as exc:
            raise RuntimeError(f"Could not request monitor selection: {exc.message}") from exc

        if result.unpack()[0] != request_path:
            raise RuntimeError("The screen-cast portal returned an unexpected request handle.")

        loop.run()
    finally:
        connection.signal_unsubscribe(subscription)
        if not timed_out:
            GLib.source_remove(timeout_id)

    if timed_out:
        raise RuntimeError("Timed out waiting for the screen-cast portal.")

    response_code, results = response[0]
    if response_code != 0:
        message = "Monitor selection was cancelled." if response_code == 1 else "The screen-cast portal failed."
        raise RuntimeError(message)
    return results


class _WaylandMonitorCapture:
    _FRAME_TIMEOUT_SECONDS = 30

    def __init__(self) -> None:
        try:
            import gi

            gi.require_version("Gio", "2.0")
            gi.require_version("Gst", "1.0")
            gi.require_version("GstVideo", "1.0")
            from gi.repository import Gio, GLib, Gst, GstVideo
        except (ImportError, ValueError) as exc:
            raise RuntimeError(
                "Wayland monitor capture requires PyGObject, GStreamer, and the screen-cast portal."
            ) from exc

        Gst.init(None)
        self._Gio = Gio
        self._GLib = GLib
        self._Gst = Gst
        self._GstVideo = GstVideo
        self._connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self._session_handle = None
        self._pipewire_fd = None
        self._pipeline = None
        self._appsink = None
        self._closed = False

        try:
            self._start_stream()
        except Exception:
            self.close()
            raise

    def _start_stream(self) -> None:
        Gio = self._Gio
        GLib = self._GLib
        token = uuid.uuid4().hex

        create_token = f"create_{token}"
        create_options = {
            "handle_token": GLib.Variant("s", create_token),
            "session_handle_token": GLib.Variant("s", f"session_{token}"),
        }
        session_results = _portal_request(
            self._connection,
            "CreateSession",
            GLib.Variant("(a{sv})", (create_options,)),
            create_token,
            Gio,
            GLib,
        )
        self._session_handle = session_results.get("session_handle")
        if not self._session_handle:
            raise RuntimeError("The screen-cast portal did not return a session handle.")

        select_token = f"select_{token}"
        select_options = {
            "handle_token": GLib.Variant("s", select_token),
            "types": GLib.Variant("u", 1),
            "multiple": GLib.Variant("b", False),
        }
        _portal_request(
            self._connection,
            "SelectSources",
            GLib.Variant("(oa{sv})", (self._session_handle, select_options)),
            select_token,
            Gio,
            GLib,
        )

        start_token = f"start_{token}"
        start_options = {"handle_token": GLib.Variant("s", start_token)}
        start_results = _portal_request(
            self._connection,
            "Start",
            GLib.Variant("(osa{sv})", (self._session_handle, "", start_options)),
            start_token,
            Gio,
            GLib,
        )
        streams = start_results.get("streams", [])
        if len(streams) != 1:
            raise RuntimeError(f"Expected one selected monitor stream, but got {len(streams)}.")
        node_id, stream_properties = streams[0]

        try:
            reply, fd_list = self._connection.call_with_unix_fd_list_sync(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.ScreenCast",
                "OpenPipeWireRemote",
                GLib.Variant("(oa{sv})", (self._session_handle, {})),
                GLib.VariantType.new("(h)"),
                Gio.DBusCallFlags.NONE,
                10000,
                None,
                None,
            )
        except GLib.Error as exc:
            raise RuntimeError(f"Could not connect to the selected monitor: {exc.message}") from exc
        self._pipewire_fd = fd_list.get(reply.unpack()[0])

        Gst = self._Gst
        source = Gst.ElementFactory.make("pipewiresrc", "monitor-source")
        converter = Gst.ElementFactory.make("videoconvert", "monitor-converter")
        sink = Gst.ElementFactory.make("appsink", "monitor-output")
        if any(element is None for element in (source, converter, sink)):
            raise RuntimeError("GStreamer needs the pipewiresrc, videoconvert, and appsink plugins.")

        source.set_property("fd", self._pipewire_fd)
        bufferpool_property = source.find_property("use-bufferpool")
        if bufferpool_property is not None:
            source.set_property("use-bufferpool", False)
        keepalive_property = source.find_property("keepalive-time")
        if keepalive_property is not None:
            source.set_property("keepalive-time", 100)
        pipewire_serial = stream_properties.get("pipewire-serial")
        if pipewire_serial is not None and source.find_property("target-object") is not None:
            source.set_property("target-object", str(pipewire_serial))
        else:
            source.set_property("path", str(node_id))
        sink.set_property("caps", Gst.Caps.from_string("video/x-raw,format=RGB"))
        sink.set_property("max-buffers", 1)
        sink.set_property("drop", True)
        sink.set_property("sync", False)

        self._pipeline = Gst.Pipeline.new("single-monitor-capture")
        for element in (source, converter, sink):
            self._pipeline.add(element)
        if not source.link(converter) or not converter.link(sink):
            raise RuntimeError("Could not connect the PipeWire screenshot pipeline.")
        self._appsink = sink
        if self._pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise RuntimeError("Could not start the PipeWire screenshot pipeline.")

    def capture(self, output_path: str) -> None:
        sample = self._appsink.emit(
            "try-pull-sample", self._FRAME_TIMEOUT_SECONDS * self._Gst.SECOND
        )
        if sample is None:
            message = self._pipeline.get_bus().timed_pop_filtered(
                0, self._Gst.MessageType.ERROR | self._Gst.MessageType.EOS
            )
            if message is not None and message.type == self._Gst.MessageType.ERROR:
                error, debug = message.parse_error()
                detail = f" ({debug})" if debug else ""
                raise RuntimeError(f"PipeWire capture failed: {error.message}{detail}")
            raise RuntimeError(
                f"No frame received from the selected monitor within "
                f"{self._FRAME_TIMEOUT_SECONDS} seconds after screen sharing was approved."
            )

        caps = sample.get_caps()
        video_info = self._GstVideo.VideoInfo.new_from_caps(caps)
        if video_info is None:
            raise RuntimeError("Could not read the selected monitor's video format.")

        buffer = sample.get_buffer()
        success, mapped = buffer.map(self._Gst.MapFlags.READ)
        if not success:
            raise RuntimeError("Could not read a frame from the selected monitor.")

        try:
            from PIL import Image

            image = Image.frombytes(
                "RGB",
                (video_info.width, video_info.height),
                mapped.data,
                "raw",
                "RGB",
                video_info.stride[0],
                1,
            )
            image.save(output_path, format="BMP")
        finally:
            buffer.unmap(mapped)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True

        if self._pipeline is not None:
            self._pipeline.set_state(self._Gst.State.NULL)
        if self._pipewire_fd is not None:
            try:
                os.close(self._pipewire_fd)
            except OSError as exc:
                if exc.errno != errno.EBADF:
                    raise
            self._pipewire_fd = None
        if self._session_handle is not None:
            try:
                self._connection.call_sync(
                    "org.freedesktop.portal.Desktop",
                    self._session_handle,
                    "org.freedesktop.portal.Session",
                    "Close",
                    self._GLib.Variant("()", ()),
                    self._GLib.VariantType.new("()"),
                    self._Gio.DBusCallFlags.NONE,
                    2000,
                    None,
                )
            except self._GLib.Error as exc:
                print(f"Warning: could not close the screen-cast session: {exc.message}", file=sys.stderr)
            self._session_handle = None


class _X11MonitorCapture:
    def __init__(self) -> None:
        xrandr = shutil.which("xrandr")
        if not xrandr:
            raise RuntimeError("Selecting one X11 monitor requires xrandr.")

        result = subprocess.run(
            [xrandr, "--listmonitors"], check=True, capture_output=True, text=True
        )
        monitors = []
        pattern = re.compile(
            r"\s*\d+:\s+\S+\s+(\d+)/\d+x(\d+)/\d+([+-]\d+)([+-]\d+)"
        )
        for line in result.stdout.splitlines()[1:]:
            match = pattern.match(line)
            if match:
                width, height, x, y = map(int, match.groups())
                monitors.append((line.split()[1].lstrip("+*"), x, y, width, height))
        if not monitors:
            raise RuntimeError("xrandr did not report any monitors.")

        for number, (name, _, _, width, height) in enumerate(monitors, start=1):
            print(f"{number}: {name} ({width}x{height})")

        while True:
            try:
                selection = int(input(f"Select a monitor (1-{len(monitors)}): ")) - 1
            except ValueError:
                print("Enter a monitor number from the list.")
                continue
            if 0 <= selection < len(monitors):
                break
            print("That monitor number is not in the list.")

        _, x, y, width, height = monitors[selection]
        self._bbox = (x, y, x + width, y + height)

    def capture(self, output_path: str) -> None:
        try:
            from PIL import ImageGrab
        except ImportError as exc:
            raise RuntimeError("X11 monitor capture requires Pillow.") from exc
        ImageGrab.grab(bbox=self._bbox).save(output_path, format="BMP")

    def close(self) -> None:
        pass


_capture_device = None


def capture_screen(output_path: str = "screenshot.bmp") -> None:
    """Capture one frame from the monitor selected on the first call."""
    global _capture_device
    if _capture_device is None:
        if os.environ.get("WAYLAND_DISPLAY"):
            _capture_device = _WaylandMonitorCapture()
        elif os.environ.get("DISPLAY"):
            _capture_device = _X11MonitorCapture()
        else:
            raise RuntimeError("No graphical desktop session detected; start a GUI session before capturing the screen.")
    _capture_device.capture(output_path)


def close_screen_capture() -> None:
    """Stop the persistent monitor stream so a later capture can select another monitor."""
    global _capture_device
    capture_device, _capture_device = _capture_device, None
    if capture_device is not None:
        capture_device.close()


def capture_loop(output_path: str = "screenshot.bmp", interval_seconds: float = 0.1) -> None:
    """Continuously overwrite the latest screenshot until interrupted with Ctrl+C."""
    if interval_seconds < 0:
        raise ValueError("interval_seconds must be non-negative.")

    debug = os.environ.get("SCREENCOPPY_DEBUG") == "1"
    frame_number = 0
    previous_pixels = None
    previous_source_pixels = None
    try:
        with tail.TailConnection() as connection:
            while True:
                frame_number += 1
                if debug:
                    print(f"Frame {frame_number}: capturing", flush=True)
                capture_screen(output_path)
                with Image.open(output_path) as image:
                    source_size = image.size
                    source_pixels = image.convert("RGB").tobytes() if debug else None
                    resized_image = image.resize((20, 15))
                pixels = resized_image.tobytes()
                if previous_pixels is None:
                    pixel_change = "first frame"
                else:
                    pixel_change = "changed" if pixels != previous_pixels else "unchanged"
                previous_pixels = pixels
                if debug:
                    if previous_source_pixels is None:
                        source_change = "first frame"
                    else:
                        source_change = (
                            "changed" if source_pixels != previous_source_pixels else "unchanged"
                        )
                    previous_source_pixels = source_pixels
                resized_image.save(output_path, format="BMP")
                if debug:
                    print(
                        f"Frame {frame_number}: captured {source_size} "
                        f"(source {source_change}; LED image {pixel_change})",
                        flush=True,
                    )
                    print(f"Frame {frame_number}: sending to Arduino", flush=True)
                draw.draw_image_to_tail(output_path, connection)
                if debug:
                    print(f"Frame {frame_number}: sent", flush=True)
                os.remove(output_path)
                time.sleep(interval_seconds)
    except KeyboardInterrupt:
        pass
    finally:
        close_screen_capture()


atexit.register(close_screen_capture)


if __name__ == "__main__":
    capture_loop()
