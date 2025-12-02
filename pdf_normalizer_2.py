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

# --- Constants ---
PAGE_WIDTH_PTS = 8.5 * 72
PAGE_HEIGHT_PTS = 11 * 72
MARGIN_PTS = 0.5 * 72  # 0.5 inch margin

CONTENT_WIDTH = PAGE_WIDTH_PTS - 2 * MARGIN_PTS
CONTENT_HEIGHT = PAGE_HEIGHT_PTS - 2 * MARGIN_PTS

CROP_THRESHOLD = 220 
JPEG_QUALITY = 75

# --- Core Logic ---

def normalize_pdf(path):
    """Opens a PDF, checks for non-standard pages, and transforms them."""
    doc = fitz.open(path)
    
    pages_processed = 0

    # We iterate over a copy of page numbers in reverse.
    for page_num in reversed(range(len(doc))):
        page = doc[page_num]
        rect = page.rect
        width, height = rect.width, rect.height
        
        # --- Page Skipping Logic ---
        # Skip ONLY pages that are exactly standard Letter size (portrait or landscape).
        is_portrait_letter = (abs(width - PAGE_WIDTH_PTS) < 1.0 and abs(height - PAGE_HEIGHT_PTS) < 1.0)
        is_landscape_letter = (abs(width - PAGE_HEIGHT_PTS) < 1.0 and abs(height - PAGE_WIDTH_PTS) < 1.0)

        if is_portrait_letter or is_landscape_letter:
            continue
        
        # --- REVERTED LOGIC: Use Brute-Force Rasterization ---
        # This fixes the "No pages found" bug by forcing the creation of an image 
        # from the page content, but it will cause file size bloat.
        try:
            # Force conversion of entire page to a grayscale pixmap
            pix = page.get_pixmap(colorspace=fitz.csGRAY, alpha=False)
            
            # Use PIL to load the pixmap data
            img = Image.frombytes("L", [pix.width, pix.height], pix.samples)

        except Exception as e:
            # If rasterization fails (e.g., page is pure vector and empty)
            print(f"Error rasterizing page {page_num + 1}: {e}")
            continue

        # --- Darkspace Trimming Logic ---
        # Invert image so dark background becomes white and can be trimmed by threshold
        img_gray_for_trimming = img.point(lambda p: 255 - p)
        
        # Find the bounding box of the non-dark-background content
        bbox_crop = img_gray_for_trimming.getbbox(CROP_THRESHOLD)
        
        if bbox_crop:
            # Apply the crop coordinates to the newly rasterized image
            img_cropped = img.crop(bbox_crop)
        else:
            img_cropped = img

        # --- Grayscale Conversion (Already done by get_pixmap, kept for future proofing) ---
        if img_cropped.mode not in ('L', '1'):
            img_cropped = img_cropped.convert('L')
        
        # --- Step 2: Determine Orientation and Page Dimensions ---
        c_width, c_height = img_cropped.size
        
        if c_width > c_height:
            # Landscape content -> Landscape page (11x8.5)
            new_w_pts = PAGE_HEIGHT_PTS
            new_h_pts = PAGE_WIDTH_PTS
            max_content_w = CONTENT_HEIGHT
            max_content_h = CONTENT_WIDTH
        else:
            # Portrait content -> Portrait page (8.5x11)
            new_w_pts = PAGE_WIDTH_PTS
            new_h_pts = PAGE_HEIGHT_PTS
            max_content_w = CONTENT_WIDTH
            max_content_h = CONTENT_HEIGHT

        # --- Step 3: Resize to Fit Inside Margins ---
        scale_w = max_content_w / c_width
        scale_h = max_content_h / c_height
        scale = min(scale_w, scale_h)
        
        new_size = (int(c_width * scale), int(c_height * scale))
        img_resized = img_cropped.resize(new_size, Image.Resampling.LANCZOS)
        
        # --- Step 4: Re-compress and Insert ---
        temp_output = io.BytesIO()
        # Enforce JPEG for final output (75 quality is retained)
        img_resized.save(temp_output, format='JPEG', quality=JPEG_QUALITY)
        temp_output.seek(0)
        
        # Create the replacement page
        new_page = doc.new_page(
            pno=page_num,  # Insert at the same position
            width=new_w_pts,
            height=new_h_pts
        )
        
        # Calculate insertion coordinates (centered on the new page)
        x = (new_w_pts - new_size[0]) / 2
        y = (new_h_pts - new_size[1]) / 2
        
        # Insert the new, compressed image
        new_page.insert_image(
            fitz.Rect(x, y, x + new_size[0], y + new_size[1]),
            stream=temp_output.read(),
            overlay=True
        )
        
        # Delete the original page
        doc.delete_page(page_num + 1)
        pages_processed += 1
                

    # --- Save Output ---
    base, ext = os.path.splitext(path)
    output_path = f"{base}_scl.pdf"

    if pages_processed == 0:
        print("No non-standard sized pages were found. File not modified.")
        sys.exit(0)

    try:
        # Saving with aggressive cleanup and compression
        doc.save(output_path, garbage=4, clean=True, deflate=True) 
        print(f"Normalized PDF saved as: {output_path}")
    except Exception as e:
        print(f"Error saving PDF: {e}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Drag a PDF file onto this script.")
        sys.exit(1)

    input_pdf = sys.argv[1]
    normalize_pdf(input_pdf)