import boto3
import fitz  # PyMuPDF
from PIL import Image
import io
import os
import asyncio
from app.config import get_settings

# Shared separator constant used across OCR and classification
PAGE_SEPARATOR = "--- PAGE BREAK ---"

# Debug logging flag - set to False to disable debug output
DEBUG_OCR = True

def log_debug(message):
    """Print debug message if debugging is enabled"""
    if DEBUG_OCR:
        print(message)

async def run_ocr(pdf_path):
    """Extract text from PDF using AWS Textract (Concurrent)"""
    settings = get_settings()
    
    from botocore.config import Config
    
    # Initialize Textract client with larger connection pool
    config = Config(max_pool_connections=30)
    textract = boto3.client(
        'textract',
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
        config=config
    )
    
    def _process_page(page_bytes):
        """Synchronous boto3 call to run in a thread"""
        import fitz
        # Re-open page bytes in thread to extract pixmap without blocking main loop
        doc = fitz.open("pdf", page_bytes)
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        img_bytes = pix.tobytes("jpeg") # JPEG is faster to encode
        doc.close()
        
        response = textract.detect_document_text(Document={'Bytes': img_bytes})
        
        words = [b for b in response.get('Blocks', []) if b['BlockType'] == 'WORD']
        if not words:
            return ""
            
        # Determine document orientation using Textract Polygon vectors
        dx_total = 0
        dy_total = 0
        for w in words:
            poly = w.get('Geometry', {}).get('Polygon', [])
            if len(poly) >= 2:
                dx_total += (poly[1]['X'] - poly[0]['X'])
                dy_total += (poly[1]['Y'] - poly[0]['Y'])

        if abs(dx_total) > abs(dy_total):
            # Horizontal orientation
            if dx_total > 0:
                # Normal (0 deg)
                sort_lines_by = lambda w: w['Geometry']['BoundingBox']['Top']
                reverse_lines = False
                sort_words_by = lambda w: w['Geometry']['BoundingBox']['Left']
                reverse_words = False
            else:
                # Upside down (180 deg)
                sort_lines_by = lambda w: w['Geometry']['BoundingBox']['Top'] 
                reverse_lines = True
                sort_words_by = lambda w: w['Geometry']['BoundingBox']['Left'] 
                reverse_words = True
            cluster_axis = 'Top'
        else:
            # Vertical orientation
            if dy_total > 0:
                # Rotated 90 deg CW
                sort_lines_by = lambda w: w['Geometry']['BoundingBox']['Left']
                reverse_lines = True
                sort_words_by = lambda w: w['Geometry']['BoundingBox']['Top']
                reverse_words = False
            else:
                # Rotated 90 deg CCW
                sort_lines_by = lambda w: w['Geometry']['BoundingBox']['Left']
                reverse_lines = False
                sort_words_by = lambda w: w['Geometry']['BoundingBox']['Top']
                reverse_words = True
            cluster_axis = 'Left'

        words.sort(key=sort_lines_by, reverse=reverse_lines)

        page_text = []
        current_line = []
        current_cluster_val = None
        threshold = 0.015 # 1.5%

        for w in words:
            val = w['Geometry']['BoundingBox'][cluster_axis]
            if current_cluster_val is None:
                current_cluster_val = val
                current_line.append(w)
            elif abs(val - current_cluster_val) <= threshold:
                current_line.append(w)
            else:
                current_line.sort(key=sort_words_by, reverse=reverse_words)
                page_text.append(' '.join(x['Text'] for x in current_line))
                current_cluster_val = val
                current_line = [w]

        if current_line:
            current_line.sort(key=sort_words_by, reverse=reverse_words)
            page_text.append(' '.join(x['Text'] for x in current_line))
            
        return '\n'.join(page_text)
    
    try:
        pdf_doc = fitz.open(pdf_path)
        total_pages = len(pdf_doc)
        
        tasks = []
        for page_num in range(total_pages):
            # Extract single page as bytes to pass to thread
            page_doc = fitz.open()
            page_doc.insert_pdf(pdf_doc, from_page=page_num, to_page=page_num)
            page_bytes = page_doc.write()
            page_doc.close()
            
            # Create a thread task for the rendering + network call
            task = asyncio.to_thread(_process_page, page_bytes)
            tasks.append(task)
            
        pdf_doc.close()
        
        # Increase concurrency to 30 to handle large documents much faster
        sem = asyncio.Semaphore(30)
        
        async def _run_with_sem(t):
            async with sem:
                return await t
                
        # Gather all results concurrently
        results = await asyncio.gather(*(_run_with_sem(t) for t in tasks))
        
        # Join all pages with page separator
        final_text = f'\n\n{PAGE_SEPARATOR}\n\n'.join(results)
        
        return final_text
        
    except Exception as e:
        raise Exception(f"OCR failed: {str(e)}")