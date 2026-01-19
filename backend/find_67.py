import cv2
import numpy as np
import easyocr

class Find_67:
    def __init__(self, use_gpu=False):
        # Initialize once to save memory/time
        self.reader = easyocr.Reader(['en'], gpu=use_gpu)

    def _preprocess(self, img_path):
        """Reference preprocessing logic kept intact."""
        img = cv2.imread(img_path)
        if img is None:
            return None
        
        # 1. Scaling logic
        height, width = img.shape[:2]
        if width < 1000:
            img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            
        # 2. Grayscale & Contrast
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        return clahe.apply(gray)

    def get_67_count(self, img_path, min_confidence=0.25):
        img = cv2.imread(img_path)
        if img is None: 
            return 0

        # 1. Resize to speed up CPU processing (Prevents the 1-minute lag)
        h, w = img.shape[:2]
        new_h = 800 # Fixed height for consistency
        new_w = int(w * (new_h / h))
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

        # 2. Convert to Grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 3. OCR with Paragraph Mode
        # REMOVED allowlist: This prevents the AI from forcing letters into number shapes.
        ocr_results = self.reader.readtext(
            gray, 
            paragraph=True
        )

        count = 0
        for (bbox, text) in ocr_results:
            # Filtering logic: Only keep digits for the '67' check.
            # This ignores blocks like "find us at" because they contain no digits.
            clean_text = "".join(ch for ch in text if ch.isdigit())
            
            # Count occurrences of '67' in the digit-only version of the string
            found_in_block = clean_text.count("67")
            count += found_in_block
            
            print(f"DEBUG: Found block '{text}' | Cleaned: '{clean_text}' | '67' Count: {found_in_block}") 
            
            # Draw the visual debug boxes
            top_left = tuple(map(int, bbox[0]))
            bottom_right = tuple(map(int, bbox[2]))

            # Green box for successful detection, Red if it hallucinated text but no '67'
            color = (0, 255, 0) if found_in_block > 0 else (0, 0, 255)
            cv2.rectangle(img, top_left, bottom_right, color, 2)
            
            cv2.putText(img, text, (top_left[0], top_left[1] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            
            print(f"DEBUG: Location at {top_left}")

        output_path = "/Users/zihaolin/Projects/67_game/backend/debug/output.jpg"
        cv2.imwrite(output_path, img)
        print(f"Visual debug saved to: {output_path}")
                
        return count