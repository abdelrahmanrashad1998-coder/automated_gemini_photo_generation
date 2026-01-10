#!/usr/bin/env python3
"""
Test script for logo removal function.
Usage: python test_logo_removal.py <image_path>
"""

import sys
import os
import shutil
import cv2
import numpy as np
from PIL import Image

def remove_gemini_logo(image_path, output_path=None):
    """Remove Gemini logo from image using custom content-aware fill.
    
    Uses patch-based sampling from surrounding areas for natural-looking results.
    
    Args:
        image_path: Path to the input image file
        output_path: Path to save the output (optional, defaults to input_name_no_logo.jpg)
    
    Returns:
        True if processing succeeded, False otherwise
    """
    try:
        # Determine output path
        if output_path is None:
            base, ext = os.path.splitext(image_path)
            output_path = f"{base}_no_logo{ext}"
        
        # Read image with OpenCV
        img = cv2.imread(image_path)
        if img is None:
            print(f"❌ Error: Could not read image: {image_path}")
            return False
        
        height, width = img.shape[:2]
        print(f"📐 Image dimensions: {width}x{height}")
        
        # Define logo area
        logo_height = 120
        logo_width = 200
        offset_from_bottom = 5
        offset_from_right = 5
        
        if width <= (logo_width + offset_from_right) or height <= (logo_height + offset_from_bottom):
            print(f"❌ Image too small to process logo area ({width}x{height})")
            return False
        
        # Calculate logo region
        mask_top = height - logo_height - offset_from_bottom
        mask_bottom = height - offset_from_bottom
        mask_left = width - logo_width - offset_from_right
        mask_right = width - offset_from_right
        
        print(f"🎯 Logo area: [{mask_left}:{mask_right}, {mask_top}:{mask_bottom}]")
        
        # Sample region from left side (mirror approach)
        sample_width = logo_width
        sample_left = max(0, mask_left - sample_width - 50)  # Sample from left with gap
        sample_right = sample_left + sample_width
        
        # Get the sample patch
        sample_patch = img[mask_top:mask_bottom, sample_left:sample_right].copy()
        
        # Resize if needed to match logo area exactly
        if sample_patch.shape[:2] != (mask_bottom - mask_top, mask_right - mask_left):
            sample_patch = cv2.resize(sample_patch, (mask_right - mask_left, mask_bottom - mask_top))
        
        # Create smooth blending at edges using Gaussian weight
        print("🎨 Applying content-aware fill with edge blending...")
        
        # Copy sample to logo area
        result = img.copy()
        result[mask_top:mask_bottom, mask_left:mask_right] = sample_patch
        
        # Blend edges for seamless transition
        blend_size = 15  # pixels to blend at edges
        
        # Blend left edge
        for i in range(blend_size):
            alpha = i / blend_size
            result[mask_top:mask_bottom, mask_left + i] = \
                (alpha * sample_patch[:, i] + (1 - alpha) * img[mask_top:mask_bottom, mask_left + i]).astype(np.uint8)
        
        # Blend top edge  
        for i in range(blend_size):
            alpha = i / blend_size
            result[mask_top + i, mask_left:mask_right] = \
                (alpha * sample_patch[i, :] + (1 - alpha) * img[mask_top + i, mask_left:mask_right]).astype(np.uint8)
        
        # Save result
        cv2.imwrite(output_path, result, [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(f"✅ Removed logo using patch-based content-aware fill")
        print(f"💾 Saved to: {output_path}")
        
        # Save mask for debugging
        mask_debug = np.zeros((height, width), dtype=np.uint8)
        mask_debug[mask_top:mask_bottom, mask_left:mask_right] = 255
        mask_path = f"{os.path.splitext(output_path)[0]}_mask.png"
        cv2.imwrite(mask_path, mask_debug)
        print(f"🔍 Mask saved to: {mask_path}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    if len(sys.argv) < 2:
        print("Usage: python test_logo_removal.py <image_path> [output_path]")
        print("\nExample:")
        print("  python test_logo_removal.py my_image.jpg")
        print("  python test_logo_removal.py my_image.jpg cleaned.jpg")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not os.path.exists(input_path):
        print(f"❌ Error: File not found: {input_path}")
        sys.exit(1)
    
    print("\n" + "="*60)
    print("🧪 LOGO REMOVAL TEST")
    print("="*60)
    print(f"📂 Input: {input_path}")
    
    success = remove_gemini_logo(input_path, output_path)
    
    print("="*60)
    if success:
        print("✅ SUCCESS!")
        print("\nCompare the original and processed images to verify the logo was removed.")
    else:
        print("❌ FAILED!")
    print("="*60 + "\n")
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
