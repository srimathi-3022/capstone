import re
from datetime import datetime

def collapse_whitespace(text):
    # Replace multiple spaces with single space
    text = re.sub(r' +', ' ', text)
    # Replace multiple newlines with single newline
    text = re.sub(r'\n+', '\n', text)
    return text

def strip_lines(text):
    # Strip leading/trailing whitespace from each line
    lines = text.split('\n')
    cleaned_lines = [line.strip() for line in lines]
    return '\n'.join(cleaned_lines)

def standardize_dates(text):
    # Skip dates already in YYYY-MM-DD format (don't modify them)
    # Only convert DD/MM/YYYY or DD-MM-YYYY to YYYY-MM-DD
    # Use negative lookbehind to avoid matching YYYY-MM-DD
    text = re.sub(r'(?<!\d{4}-)(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b', 
                  lambda m: f"{m.group(3)}-{m.group(2).zfill(2)}-{m.group(1).zfill(2)}", text)
    
    # Month DD YYYY to YYYY-MM-DD
    months = {
        'january': '01', 'february': '02', 'march': '03', 'april': '04',
        'may': '05', 'june': '06', 'july': '07', 'august': '08',
        'september': '09', 'october': '10', 'november': '11', 'december': '12',
        'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
        'jun': '06', 'jul': '07', 'aug': '08', 'sep': '09',
        'oct': '10', 'nov': '11', 'dec': '12'
    }
    
    def replace_month_date(match):
        month = match.group(1).lower()
        day = match.group(2).zfill(2)
        year = match.group(3)
        if month in months:
            return f"{year}-{months[month]}-{day}"
        return match.group(0)
    
    text = re.sub(r'\b([a-zA-Z]+)\s+(\d{1,2})\s+(\d{4})\b', replace_month_date, text)
    return text

def standardize_currency(text):
    # Remove spaces inside numbers like "45, 000" -> "45,000"
    text = re.sub(r'(\d+),\s+(\d+)', r'\1,\2', text)
    # Remove spaces within multi-part numbers like "1 50 000" -> "150000"
    text = re.sub(r'(\d+)\s+(\d+)(?:\s+(\d+))?', lambda m: m.group(1) + (m.group(2) or '') + (m.group(3) or ''), text)
    
    # Standardize currency symbols to "INR"
    text = re.sub(r'\b(Rs\.?|INR|₹)\s*', 'INR ', text, flags=re.IGNORECASE)
    return text

def standardize_phone_numbers(text):
    # More specific phone number patterns to avoid matching dates
    # Match phone numbers with at least 10 digits and country codes
    # Use negative lookbehind to avoid matching YYYY-MM-DD dates
    
    # Pattern 1: International format +CC followed by digits with spaces/dashes
    # Be more specific about what constitutes the end of a phone number
    text = re.sub(r'(?<!\d{4})\+(\d{1,3})[\s-]+(\d(?:[\d\s-]*\d)?)(?=\s+\w|\s*$|[^\d\s-])', 
                  lambda m: '+' + m.group(1) + re.sub(r'[\s-]', '', m.group(2)), text)
    
    # Pattern 2: Local phone numbers (5+ digits with separators, but avoid dates)
    # Only match if not preceded by 4 digits (to avoid YYYY-MM-DD)
    text = re.sub(r'(?<!\d{4})(?<!\d{4}-)(\d{5})[\s-](\d{5})(?=\s+\w|\s*$|[^\d])', r'\1\2', text)
    
    return text

def normalize_text(raw_text):
    if not raw_text:
        return raw_text
    
    text = raw_text
    text = collapse_whitespace(text)
    text = strip_lines(text)
    text = standardize_dates(text)
    text = standardize_currency(text)
    text = standardize_phone_numbers(text)
    
    return text