#!/usr/bin/env python3
"""
AI-powered logo removal using Stable Diffusion Inpainting.
TRUE content-aware fill like Photoshop's generative fill.
"""

import sys
import os
import cv2
import numpy as np
from PIL import Image
from diffusers import AutoPipelineForInpainting
import torch

def remove_gemini_logo_ai(image_path, output_path=None):
    """Remove Gemini logo using AI-powered content-aware fill.
    
    Uses Stable Diffusion inpainting model for photorealistic results.
    
    Args:
        image_path: Path to the input image
        output_path: Optional output path
    
    Returns:
        True if succeeded
    """
    try:
        if output_path is None:
            base, ext = os.path.splitext(image_path)
            output_path = f"{base}_no_logo{ext}"
        
        print("🤖 Loading AI model (Stable Diffusion Inpainting)...")
        print("   This may take a moment on first run (downloads ~5GB model)...")
        
        # Load the inpainting pipeline
        pipe = AutoPipelineForInpainting.from_pretrained(
            "runwayml/stable-diffusion-inpainting",
            torch_dtype=torch.float32,
            safety_checker=None
        )
        
        print("📂 Loading image...")
        # Load image
        img = Image.open(image_path).convert("RGB")
        width, height = img.size
        
        print(f"📐 Image dimensions: {width}x{height}")
        
        # Define logo area
        logo_height = 120
        logo_width = 200
        offset_from_bottom = 5
        offset_from_right = 5
        
        # Create mask
        mask = Image.new("L", (width, height), 0)
        mask_array = np.array(mask)
        
        # Mark logo region as white (area to inpaint)
        mask_top = height - logo_height - offset_from_bottom
        mask_bottom = height - offset_from_bottom
        mask_left = width - logo_width - offset_from_right
        mask_right = width - offset_from_right
        
        mask_array[mask_top:mask_bottom, mask_left:mask_right] = 255
        mask = Image.fromarray(mask_array)
        
        print(f"🎯 Logo area: [{mask_left}:{mask_right}, {mask_top}:{mask_bottom}]")
        print("🎨 Generating content-aware fill with AI...")
        print("   This will take 30-60 seconds...")
        
        # Generate inpainting
        result = pipe(
            prompt="seamless background, high quality, photorealistic",
            negative_prompt="text, logo, watermark, signature",
            image=img,
            mask_image=mask,
            num_inference_steps=50,
            guidance_scale=7.5
        ).images[0]
        
        # Save result
        result.save(output_path, quality=95)
        print(f"✅ AI content-aware fill complete!")
        print(f"💾 Saved to: {output_path}")
        
        # Save mask
        mask_path = f"{os.path.splitext(output_path)[0]}_mask.png"
        mask.save(mask_path)
        print(f"🔍 Mask saved to: {mask_path}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    if len(sys.argv) < 2:
        print("Usage: python test_ai_logo_removal.py <image_path> [output_path]")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not os.path.exists(input_path):
        print(f"❌ Error: File not found: {input_path}")
        sys.exit(1)
    
    print("\n" + "="*60)
    print("🤖 AI CONTENT-AWARE FILL")
    print("="*60)
    print(f"📂 Input: {input_path}")
    print()
    
    success = remove_gemini_logo_ai(input_path, output_path)
    
    print("="*60)
    if success:
        print("✅ SUCCESS!")
    else:
        print("❌ FAILED!")
    print("="*60 + "\n")
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
