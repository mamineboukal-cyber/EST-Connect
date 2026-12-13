import io
import os
import uuid

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps

# Image uploads (avatars and post images).
# Security rules:
# - at most 2 MB, only JPEG / PNG / WEBP;
# - we check the REAL content with Pillow (never the file name or the
#   Content-Type header: both are written by the browser and can lie);
# - we re-save the picture ourselves: this removes hidden data (EXIF, GPS
#   position of the photo, anything added after the image);
# - the file name is random (uuid): we never use the student's file name.

# Folder where images are saved. It is NOT inside app/static.
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "uploads")

MAX_FILE_SIZE = 2 * 1024 * 1024  # 2 MB
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
# A small file can still hold a huge picture (for example 20000 x 20000
# pixels of one colour) that would use gigabytes of memory once opened.
MAX_PIXELS = 20_000_000
AVATAR_SIZE = 256
POST_IMAGE_MAX_WIDTH = 1200


# Read the uploaded file, refusing files bigger than MAX_FILE_SIZE.
# We read one byte more than allowed: if we get it, the file is too big.
def read_upload(file: UploadFile):
    data = file.file.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="The image is too big (2 MB max).")
    return data


# Open the bytes with Pillow and check that they really are an allowed image.
# Pillow raises many different errors for broken files, so we catch them all.
def open_image(data):
    try:
        image = Image.open(io.BytesIO(data))  # reads only the header
    except Exception:
        raise HTTPException(status_code=400, detail="This file is not a valid image.")

    if image.format not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=400, detail="Only JPEG, PNG and WEBP images are allowed."
        )
    if image.width * image.height > MAX_PIXELS:
        raise HTTPException(status_code=400, detail="This image has too many pixels.")

    try:
        image.load()  # decodes all the pixels: fails if the file is broken
    except Exception:
        raise HTTPException(status_code=400, detail="This file is not a valid image.")

    # Phones store "turn this photo" in the EXIF data; we apply it now,
    # because the EXIF data is removed when we save the image again.
    image = ImageOps.exif_transpose(image)
    return image.convert("RGBA")


# Save the image as WEBP (small files, keeps transparency) with a random name.
# Returns the file name, which we store in the database.
def save_image(image):
    filename = uuid.uuid4().hex + ".webp"
    image.save(os.path.join(UPLOAD_DIR, filename), "WEBP", quality=85)
    return filename


# Check, crop to a square and resize an avatar to 256 x 256, then save it.
def save_avatar(file: UploadFile):
    image = open_image(read_upload(file))
    image = ImageOps.fit(image, (AVATAR_SIZE, AVATAR_SIZE))
    return save_image(image)


# Check a post image and make it at most 1200 pixels wide, then save it.
def save_post_image(file: UploadFile):
    image = open_image(read_upload(file))
    if image.width > POST_IMAGE_MAX_WIDTH:
        new_height = round(image.height * POST_IMAGE_MAX_WIDTH / image.width)
        image = image.resize((POST_IMAGE_MAX_WIDTH, max(new_height, 1)))
    return save_image(image)


# Delete an image file (when it is replaced or its post is deleted).
# The name always comes from our database, never from the visitor.
def delete_upload(filename):
    if filename is None:
        return
    path = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(path):
        os.remove(path)


# The address of an image in the browser (None if there is no image).
def upload_url(filename):
    if filename is None:
        return None
    return "/uploads/" + filename
