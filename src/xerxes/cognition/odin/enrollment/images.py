from io import BytesIO


def validate(raw: bytes) -> tuple[bytes, float]:
    from PIL import Image, ImageOps, ImageStat

    try:
        if not 0 < len(raw) <= 5 * 1024 * 1024:
            raise ValueError
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as img:
            if (
                min(img.size) < 96
                or img.width * img.height > 12000000
                or getattr(img, "is_animated", False)
            ):
                raise ValueError
            clean = ImageOps.exif_transpose(img).convert("RGB")
            clean.thumbnail((1280, 1280))
            score = min(1.0, ImageStat.Stat(clean.convert("L")).stddev[0] / 64.0)
            if score < 0.1:
                raise ValueError
            out = BytesIO()
            clean.save(out, "JPEG", quality=92)
            return out.getvalue(), round(score, 3)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("Use a clear JPEG or PNG, 96px minimum, up to 12 MP and 5 MiB") from exc
