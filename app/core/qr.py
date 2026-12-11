"""Render QR codes entirely on the application server."""

from base64 import b64encode

def qr_image(payload: str) -> str:
    import qrcode
    from qrcode.image.svg import SvgPathImage

    image = qrcode.make(payload, image_factory=SvgPathImage, border=4)
    return "data:image/svg+xml;base64," + b64encode(image.to_string()).decode("ascii")
