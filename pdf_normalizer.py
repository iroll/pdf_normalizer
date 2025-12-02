#!/usr/bin/env python3

"""
pdf_normalizer.py

Resizes and compresses raster images from scans to 8.5 x 11.
Usage: Drop a PDF onto the accompanying batch file, or run:
    python pdf_normalizer.py <folder> [--max-side N] [--jpeg-quality Q]
"""

import fitz  # PyMuPDF
import sys
import os
import io
from PIL import Image

PAGE_WIDTH_PTS = 8.5 * 72
PAGE_HEIGHT_PTS = 11 * 72
MARGIN_PTS = 0.5 * 72  # 0.5 inch margin

CONTENT_WIDTH = PAGE_WIDTH_PTS - 2 * MARGIN_PTS
CONTENT_HEIGHT = PAGE_HEIGHT_PTS - 2 * MARGIN_PTS

MAX_PAGE_DIM_PTS = 11 * 72  # normalize oversized pages only

def normalize_pdf(path):
    doc = fitz.open(path)
    for page_num in range(len(doc)):
        page = doc[page_num]
        rect = page.rect
        width, height = rect.width, rect.height

        max_side = max(width, height)
        if max_side <= MAX_PAGE_DIM_PTS:
            continue  # skip normal-sized pages

        # Render to grayscale pixmap
        pix = page.get_pixmap(colorspace=fitz.csGRAY, alpha=False)

        # Convert Pixmap to PIL Image for resizing
        img = Image.frombytes("L", [pix.width, pix.height], pix.samples)
        
        # Store original dimensions before cropping
        orig_width, orig_height = img.width, img.height
        
        # Find bounding box of non-white content
        threshold = 220
        bw_img = img.point(lambda p: 255 if p > threshold else 0)
        bbox = bw_img.getbbox()
        if bbox:
            img = img.crop(bbox)

        # Determine orientation and target page size
        is_landscape = img.width > img.height
                
        if is_landscape:
            page_width, page_height = PAGE_HEIGHT_PTS, PAGE_WIDTH_PTS
            content_width, content_height = CONTENT_HEIGHT, CONTENT_WIDTH
        else:
            page_width, page_height = PAGE_WIDTH_PTS, PAGE_HEIGHT_PTS
            content_width, content_height = CONTENT_WIDTH, CONTENT_HEIGHT

        # Determine scale
        orig_aspect = orig_width / orig_height
        scale = min(content_width / orig_width, content_height / (orig_width / orig_aspect))
        new_width = int(img.width * scale)
        new_height = int(img.height * scale)
        img = img.resize((new_width, new_height), Image.LANCZOS)

        # Save as JPG in memory
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="JPEG", quality=75, optimize=True)

        # Create new blank page with margins
        img_pdf = fitz.open()
        img_pdf.insert_page(-1, width=page_width, height=page_height)
        img_page = img_pdf[-1]

        # Calculate image placement with margins
        x0 = (page_width - new_width) // 2
        y0 = (page_height - new_height) // 2
        img_rect = fitz.Rect(x0, y0, x0 + new_width, y0 + new_height)

        img_page.insert_image(img_rect, stream=img_bytes.getvalue())

        # Replace page in original document
        doc.delete_page(page_num)
        doc.insert_pdf(img_pdf, from_page=0, to_page=0, start_at=page_num)

    # Save result
    base, ext = os.path.splitext(path)
    output_path = f"{base}_scl.pdf"

    try:
        doc.save(output_path, deflate=True)
        print(f"Normalized PDF saved as: {output_path}")
    except Exception as e:
        print(f"Error saving PDF: {e}")
        sys.exit(1)
    finally:
        doc.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Drag a PDF file onto this script.")
        sys.exit(1)

    input_pdf = sys.argv[1]
    normalize_pdf(input_pdf)
