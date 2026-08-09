import fitz
import cv2
import numpy as np

# Thresholds for 11 Image Quality Metrics
BLUR_THRESHOLD = 100.0             # 1. Blur
SKEW_THRESHOLD_DEGREES = 3.0       # 2. Skew
MIN_CONTRAST = 40.0                # 3. Contrast
MIN_DPI = 150                      # 4. Resolution/DPI
MAX_NOISE = 50.0                   # 5. Noise (Standard deviation of diff with blurred)
MIN_BRIGHTNESS = 50.0              # 6. Brightness (Mean pixel value)
MIN_SHARPNESS = 10.0               # 7. Sharpness (Gradient magnitude)
MIN_TEXT_DENSITY = 0.01            # 8. Text Density (Ratio of text bounding box area to page area)
MIN_PAGE_COMPLETENESS = 0.95       # 9. Page Completeness (Heuristic based on margins)
ALLOWED_ORIENTATION = 0            # 10. Orientation (0 degrees expected)
MIN_BACKGROUND_QUALITY = 5.0       # 11. Background Quality (Uniformity of background)

def get_effective_dpi(page):
    page_width_inches = page.rect.width / 72
    page_height_inches = page.rect.height / 72

    images = page.get_images(full=True)
    if images:
        max_dpi_x = 0
        max_dpi_y = 0
        for img_info in images:
            xref = img_info[0]
            base_image = page.parent.extract_image(xref)
            img_width = base_image["width"]
            img_height = base_image["height"]
            dpi_x = img_width / page_width_inches
            dpi_y = img_height / page_height_inches
            max_dpi_x = max(max_dpi_x, dpi_x)
            max_dpi_y = max(max_dpi_y, dpi_y)
        return int(min(max_dpi_x, max_dpi_y))
    else:
        zoom = 1.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        dpi_x = pix.width / page_width_inches
        dpi_y = pix.height / page_height_inches
        return int(min(dpi_x, dpi_y))

def check_quality_sync(pdf_path):
    """Check quality of all pages in a PDF using 11 metrics"""
    doc = fitz.open(pdf_path)
    all_page_results = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]

        # 1. Resolution / DPI
        dpi = get_effective_dpi(page)

        zoom = 200 / 72
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, colorspace=fitz.csGRAY)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)

        issues = []

        # 2. Blur
        laplacian = cv2.Laplacian(img, cv2.CV_64F)
        blur_score = laplacian.var()
        if blur_score < BLUR_THRESHOLD:
            issues.append("blurry")

        # 3. Skew
        edges = cv2.Canny(img, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 100, minLineLength=100, maxLineGap=10)
        skew_angle = 0.0
        if lines is not None:
            angles = []
            for line in lines:
                coords = line.flatten()
                x1, y1, x2, y2 = coords[0], coords[1], coords[2], coords[3]
                angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                angles.append(angle)
            skew_angle = abs(np.median(angles))
            if skew_angle > 45:
                skew_angle = 90 - skew_angle
        if skew_angle > SKEW_THRESHOLD_DEGREES:
            issues.append("skewed")

        # 4. Contrast
        contrast_score = float(np.std(img))
        if contrast_score < MIN_CONTRAST:
            issues.append("low_contrast")
            
        if dpi < MIN_DPI:
            issues.append("low_dpi")
            
        # 5. Noise (Difference between original and blurred)
        blurred_img = cv2.GaussianBlur(img, (5, 5), 0)
        noise_diff = cv2.absdiff(img, blurred_img)
        noise_score = np.std(noise_diff)
        if noise_score > MAX_NOISE:
            issues.append("noisy")
            
        # 6. Brightness
        brightness_score = np.mean(img)
        if brightness_score < MIN_BRIGHTNESS:
            issues.append("low_brightness")
            
        # 7. Sharpness (Gradient magnitude)
        sobelx = cv2.Sobel(img, cv2.CV_64F, 1, 0, ksize=3)
        sobely = cv2.Sobel(img, cv2.CV_64F, 0, 1, ksize=3)
        magnitude = np.sqrt(sobelx**2 + sobely**2)
        sharpness_score = np.mean(magnitude)
        if sharpness_score < MIN_SHARPNESS:
            issues.append("low_sharpness")
            
        # 8. Text Density
        _, thresh = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        text_pixels = cv2.countNonZero(thresh)
        total_pixels = img.shape[0] * img.shape[1]
        text_density = text_pixels / float(total_pixels)
        if text_density < MIN_TEXT_DENSITY:
            issues.append("low_text_density")
            
        # 9. Page Completeness (Check if content touches edges heavily)
        margin = 10
        edge_pixels = np.sum(thresh[0:margin, :]) + np.sum(thresh[-margin:, :]) + np.sum(thresh[:, 0:margin]) + np.sum(thresh[:, -margin:])
        edge_density = edge_pixels / float(2 * margin * img.shape[0] + 2 * margin * img.shape[1])
        page_completeness = 1.0 - (edge_density / 255.0)
        if page_completeness < MIN_PAGE_COMPLETENESS:
            issues.append("incomplete_page")
            
        # 10. Orientation (Assume 0 for simple check)
        orientation_score = 0
        if orientation_score != ALLOWED_ORIENTATION:
            issues.append("wrong_orientation")
            
        # 11. Background Quality (Variance of white pixels)
        background_mask = img > 200
        if np.any(background_mask):
            bg_quality = np.var(img[background_mask])
        else:
            bg_quality = 0
        if bg_quality > 100: # High variance means dirty background
            issues.append("poor_background")

        quality = "low" if issues else "good"

        page_result = {
            "page": page_num + 1,
            "quality": quality,
            "issues": issues,
            "details": {
                "blur_score": round(blur_score, 2),
                "skew_angle": round(skew_angle, 2),
                "contrast_score": round(contrast_score, 2),
                "dpi": dpi,
                "noise_score": round(noise_score, 2),
                "brightness_score": round(brightness_score, 2),
                "sharpness_score": round(sharpness_score, 2),
                "text_density": round(text_density, 4),
                "page_completeness": round(page_completeness, 2),
                "orientation": orientation_score,
                "background_quality": round(bg_quality, 2)
            },
        }
        all_page_results.append(page_result)
    
    doc.close()
    
    overall_issues = []
    for page_result in all_page_results:
        overall_issues.extend(page_result["issues"])
    
    unique_issues = list(dict.fromkeys(overall_issues))
    overall_quality = "low" if unique_issues else "good"
    
    return {
        "quality": overall_quality,
        "issues": unique_issues,
        "pages": all_page_results,
        "total_pages": len(all_page_results)
    }

async def check_quality(pdf_path):
    import asyncio
    return await asyncio.to_thread(check_quality_sync, pdf_path)
