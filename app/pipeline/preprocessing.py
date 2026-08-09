import os
import fitz
import cv2
import numpy as np
from PIL import Image
from app.pipeline.quality_check import check_quality_sync

def measure_image(img):
    laplacian = cv2.Laplacian(img, cv2.CV_64F)
    blur_score = round(laplacian.var(), 2)
    contrast_score = round(float(np.std(img)), 2)
    return {"blur_score": blur_score, "contrast_score": contrast_score}

def preprocess_sync(pdf_path, issues):
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    
    before_quality = check_quality_sync(pdf_path)
    
    processed_images = []
    
    for page_num in range(total_pages):
        page = doc[page_num]
        
        zoom = 200 / 72
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        else:
            gray = img.copy()

        processed = gray.copy()

        # Apply fixes to this page based on detected issues
        
        if "blurry" in issues or "low_sharpness" in issues:
            # Apply unsharp masking to increase sharpness
            blurred = cv2.GaussianBlur(processed, (0, 0), 3)
            processed = cv2.addWeighted(processed, 1.5, blurred, -0.5, 0)

        if "low_contrast" in issues or "low_brightness" in issues:
            # Apply Contrast Limited Adaptive Histogram Equalization (CLAHE)
            processed = np.uint8(processed)
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            processed = clahe.apply(processed)
            
            # Gamma correction
            gamma = 1.5
            inv_gamma = 1.0 / gamma
            table = np.array([((i / 255.0) ** inv_gamma) * 255 for i in range(256)]).astype("uint8")
            processed = cv2.LUT(processed, table)

        if "noisy" in issues or "poor_background" in issues:
            # Denoising
            processed = cv2.fastNlMeansDenoising(processed, None, h=10, templateWindowSize=7, searchWindowSize=21)

        if "skewed" in issues:
            # Deskewing
            edges = cv2.Canny(processed, 50, 150)
            lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 100, minLineLength=100, maxLineGap=10)
            if lines is not None:
                angles = []
                for line in lines:
                    coords = line.flatten()
                    x1, y1, x2, y2 = coords[0], coords[1], coords[2], coords[3]
                    angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                    angles.append(angle)
                median_angle = np.median(angles)
                if abs(median_angle) > 45:
                    median_angle = 90 - abs(median_angle) if median_angle > 0 else -(90 - abs(median_angle))
                h, w = processed.shape[:2]
                center = (w // 2, h // 2)
                rotation_matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
                processed = cv2.warpAffine(processed, rotation_matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        if "low_dpi" in issues:
            # Upscaling
            h, w = processed.shape[:2]
            processed = cv2.resize(processed, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)

        pil_img = Image.fromarray(processed)
        processed_images.append(pil_img)
        
    doc.close()
    
    # Save all processed pages as multi-page PDF
    base, ext = os.path.splitext(pdf_path)
    output_path = base + "_processed.pdf"
    
    if processed_images:
        first_page = processed_images[0]
        other_pages = processed_images[1:] if len(processed_images) > 1 else []
        
        first_page.save(
            output_path, 
            "PDF", 
            resolution=200,
            save_all=True,
            append_images=other_pages
        )
    
    after_quality = check_quality_sync(output_path)
    
    return output_path, before_quality, after_quality

async def preprocess(pdf_path, issues):
    import asyncio
    return await asyncio.to_thread(preprocess_sync, pdf_path, issues)
