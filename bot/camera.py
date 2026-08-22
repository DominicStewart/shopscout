import io

from PIL import Image
from pipecat.frames.frames import Frame, UserImageRawFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor


class LatestFrameCache(FrameProcessor):
    """Passes every frame through, remembering the newest camera frame.

    Cascade mode has no native video-in, so read_list_from_camera snapshots
    this cache and sends it to Gemini 3.7 Flash vision.
    """

    def __init__(self):
        super().__init__()
        self.latest: UserImageRawFrame | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, UserImageRawFrame):
            self.latest = frame
        await self.push_frame(frame, direction)


def frame_to_jpeg(frame: UserImageRawFrame) -> bytes:
    img = Image.frombytes(frame.format or "RGB", frame.size, frame.image)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()
