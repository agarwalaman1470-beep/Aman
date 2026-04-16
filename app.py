from flask import Flask, request, render_template, send_file
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
from io import BytesIO
from dotenv import load_dotenv
import requests
import cloudinary
import cloudinary.uploader
import cloudinary.utils
import os

# Load environment variables first
load_dotenv()

app = Flask(__name__)

REMOVE_BG_API_KEY = os.getenv("REMOVE_BG_API_KEY")
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET")

cloudinary.config(
    cloud_name=CLOUDINARY_CLOUD_NAME,
    api_key=CLOUDINARY_API_KEY,
    api_secret=CLOUDINARY_API_SECRET,
)


@app.route("/")
def index():
    return render_template("index.html")


def process_single_image(input_image_bytes, background="white", shirt_style="none", shirt_color="#4c7bbf", enhance=False, upscale=False, auto_correct=False):
    """Remove background, enhance, and return a ready-to-paste passport PIL image."""
    background_map = {
        "white": (255, 255, 255),
        "light-gray": (240, 240, 240),
        "sky-blue": (168, 210, 255),
        "studio": (15, 23, 42),
    }

    def parse_hex_color(value, default=(255, 255, 255)):
        if not value:
            return default
        if value.startswith("#"):
            color = value.lstrip("#")
            if len(color) == 3:
                color = "".join([c * 2 for c in color])
            if len(color) == 6:
                try:
                    return tuple(int(color[i:i+2], 16) for i in (0, 2, 4))
                except ValueError:
                    return default
        return background_map.get(value, default)

    bg_color = parse_hex_color(background, background_map["white"])
    shirt_rgb = parse_hex_color(shirt_color, (76, 123, 188))

    # Validate API key
    if not REMOVE_BG_API_KEY:
        raise ValueError("API_KEY_MISSING:REMOVE_BG_API_KEY_NOT_SET")
    
    # Step 1: Background removal
    response = requests.post(
        "https://api.remove.bg/v1.0/removebg",
        files={"image_file": input_image_bytes},
        data={"size": "auto"},
        headers={"X-Api-Key": REMOVE_BG_API_KEY},
    )

    if response.status_code != 200:
        try:
            error_info = response.json()
            if error_info.get("errors"):
                error_code = error_info["errors"][0].get("code", "unknown_error")
                raise ValueError(f"bg_removal_failed:{error_code}:{response.status_code}")
        except ValueError:
            raise
        except Exception:
            pass
        raise ValueError(f"bg_removal_failed:unknown:{response.status_code}")

    bg_removed = BytesIO(response.content)
    img = Image.open(bg_removed)
    img.load()  # Force load to avoid issues

    # Preserve transparency from remove.bg so the background can be replaced later.
    if img.mode == "P":
        img = img.convert("RGBA")
    elif img.mode in ("RGB", "L", "LA"):
        img = img.convert("RGBA")
    processed_img = img

    # Step 2: Upload to Cloudinary
    if not CLOUDINARY_CLOUD_NAME or not CLOUDINARY_API_KEY or not CLOUDINARY_API_SECRET:
        raise ValueError("cloudinary_config_missing")
    
    buffer = BytesIO()
    processed_img.save(buffer, format="PNG")
    buffer.seek(0)
    try:
        upload_result = cloudinary.uploader.upload(buffer, resource_type="image")
    except Exception as e:
        raise ValueError(f"cloudinary_upload_failed:{str(e)}")
    
    image_url = upload_result.get("secure_url")
    public_id = upload_result.get("public_id")

    if not image_url or not public_id:
        raise ValueError("cloudinary_upload_failed:no_url")

    # Step 3: Enhance via Cloudinary AI
    enhanced_url = cloudinary.utils.cloudinary_url(
        public_id,
        transformation=[
            {"effect": "gen_restore"},
            {"quality": "auto"},
            {"fetch_format": "auto"},
        ],
    )[0]
    try:
        enhanced_response = requests.get(enhanced_url)
        enhanced_response.raise_for_status()
        enhanced_img_data = enhanced_response.content
    except requests.RequestException as e:
        raise ValueError(f"cloudinary_enhance_failed:{str(e)}")

    img = Image.open(BytesIO(enhanced_img_data))
    img.load()  # Force load

    # Preserve transparency so we can replace the background cleanly.
    if img.mode == "P":
        img = img.convert("RGBA")
    elif img.mode in ("RGB", "L", "LA"):
        img = img.convert("RGBA")

    base = Image.new("RGBA", img.size, bg_color + (255,))
    base.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)

    if shirt_style in ("formal", "tshirt"):
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        shirt_top = int(img.height * 0.55)
        shirt_fill = shirt_rgb + (200,)

        if shirt_style == "formal":
            draw.rectangle([0, shirt_top, img.width, img.height], fill=shirt_fill)
            collar_height = int(img.height * 0.08)
            collar_left = [
                (img.width * 0.35, shirt_top),
                (img.width * 0.45, shirt_top + collar_height),
                (img.width * 0.30, shirt_top + collar_height),
            ]
            collar_right = [
                (img.width * 0.65, shirt_top),
                (img.width * 0.55, shirt_top + collar_height),
                (img.width * 0.70, shirt_top + collar_height),
            ]
            draw.polygon(collar_left, fill=(255, 255, 255, 210))
            draw.polygon(collar_right, fill=(255, 255, 255, 210))
            draw.rectangle([
                img.width * 0.28,
                shirt_top + collar_height,
                img.width * 0.72,
                shirt_top + collar_height * 2.8,
            ], fill=(255, 255, 255, 120))
        else:
            draw.rectangle([0, shirt_top, img.width, img.height], fill=shirt_fill)
            neck_radius = int(img.width * 0.12)
            neck_center = (img.width // 2, shirt_top + int(neck_radius * 0.7))
            draw.ellipse([
                neck_center[0] - neck_radius,
                neck_center[1] - neck_radius,
                neck_center[0] + neck_radius,
                neck_center[1] + neck_radius,
            ], fill=(255, 255, 255, 150))
            draw.line([
                (img.width * 0.2, shirt_top + int(neck_radius * 1.1)),
                (img.width * 0.8, shirt_top + int(neck_radius * 1.1))
            ], fill=(255, 255, 255, 140), width=4)

        passport_img = Image.alpha_composite(base, overlay).convert("RGB")
    else:
        passport_img = base.convert("RGB")

    if auto_correct:
        passport_img = ImageOps.autocontrast(passport_img, cutoff=1)

    if enhance:
        passport_img = ImageEnhance.Color(passport_img).enhance(1.1)
        passport_img = ImageEnhance.Contrast(passport_img).enhance(1.1)
        passport_img = ImageEnhance.Sharpness(passport_img).enhance(1.2)
        passport_img = passport_img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=3))

    if upscale:
        upscale_width = min(int(passport_img.width * 1.5), 4000)
        upscale_height = min(int(passport_img.height * 1.5), 4000)
        passport_img = passport_img.resize((upscale_width, upscale_height), Image.LANCZOS)

    return passport_img


@app.route("/process", methods=["POST"])
def process():
    print("==== /process endpoint hit ====")

    # Layout settings
    passport_width = int(request.form.get("width", 390))
    passport_height = int(request.form.get("height", 480))
    border = int(request.form.get("border", 2))
    spacing = int(request.form.get("spacing", 10))
    margin_x = 10
    margin_y = 10
    horizontal_gap = 10
    a4_w, a4_h = 2480, 3508

    # Collect images and their copy counts
    # Supports: image_0, image_1, ... and copies_0, copies_1, ...
    # Also supports legacy single: image + copies
    images_data = []

    # Multi-image mode
    i = 0
    while f"image_{i}" in request.files:
        file = request.files[f"image_{i}"]
        copies = int(request.form.get(f"copies_{i}", 6))
        images_data.append((file.read(), copies))
        i += 1

    # Fallback to single image mode
    if not images_data and "image" in request.files:
        file = request.files["image"]
        copies = int(request.form.get("copies", 6))
        images_data.append((file.read(), copies))

    if not images_data:
        return "No image uploaded", 400

    background_choice = request.form.get("background", "white")
    shirt_style = request.form.get("shirt_style", "none")
    shirt_color = request.form.get("shirt_color", "#4c7bbf")
    enable_enhance = request.form.get("enable_enhance", "false") == "true"
    enable_upscale = request.form.get("enable_upscale", "false") == "true"
    enable_auto_correct = request.form.get("enable_auto_correct", "false") == "true"

    print(f"DEBUG: Processing {len(images_data)} image(s)")

    # Process all images
    passport_images = []
    for idx, (img_bytes, copies) in enumerate(images_data):
        print(f"DEBUG: Processing image {idx + 1} with {copies} copies")
        try:
            img = process_single_image(
                img_bytes,
                background=background_choice,
                shirt_style=shirt_style,
                shirt_color=shirt_color,
                enhance=enable_enhance,
                upscale=enable_upscale,
                auto_correct=enable_auto_correct,
            )
            img = img.resize((passport_width, passport_height), Image.LANCZOS)
            img = ImageOps.expand(img, border=border, fill="black")
            passport_images.append((img, copies))
        except ValueError as e:
            err_str = str(e)
            print(f"ERROR processing image {idx + 1}: {err_str}")
            
            # API key errors
            if "API_KEY_MISSING" in err_str:
                return {"error": "api_key_not_configured"}, 500
            # Face detection failed (remove.bg returns this for images without faces)
            if "no_faces_detected" in err_str.lower() or "face" in err_str.lower():
                return {"error": "face_detection_failed"}, 410
            # Quota exceeded
            if "429" in err_str or "quota" in err_str.lower():
                return {"error": "quota_exceeded"}, 429
            # Cloudinary config missing
            if "cloudinary_config_missing" in err_str:
                return {"error": "cloudinary_config_missing"}, 500
            # Generic error
            return {"error": f"processing_failed: {err_str}"}, 500
        except Exception as e:
            print(f"UNEXPECTED ERROR processing image {idx + 1}: {str(e)}")
            return {"error": f"unexpected_error: {str(e)}"}, 500
                

    paste_w = passport_width + 2 * border
    paste_h = passport_height + 2 * border

    # Build all pages
    pages = []
    current_page = Image.new("RGB", (a4_w, a4_h), "white")
    x, y = margin_x, margin_y

    def new_page():
        nonlocal current_page, x, y
        pages.append(current_page)
        current_page = Image.new("RGB", (a4_w, a4_h), "white")
        x, y = margin_x, margin_y

    for passport_img, copies in passport_images:
        for _ in range(copies):
            # Move to next row if needed
            if x + paste_w > a4_w - margin_x:
                x = margin_x
                y += paste_h + spacing

            # Move to next page if needed
            if y + paste_h > a4_h - margin_y:
                new_page()

            current_page.paste(passport_img, (x, y))
            print(f"DEBUG: Placed at x={x}, y={y}")
            x += paste_w + horizontal_gap

    pages.append(current_page)
    print(f"DEBUG: Total pages = {len(pages)}")

    # Export multi-page PDF
    output = BytesIO()
    if len(pages) == 1:
        pages[0].save(output, format="PDF", dpi=(300, 300))
    else:
        pages[0].save(
            output,
            format="PDF",
            dpi=(300, 300),
            save_all=True,
            append_images=pages[1:],
        )
    output.seek(0)
    print("DEBUG: Returning PDF to client")

    return send_file(
        output,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="passport-sheet.pdf",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)