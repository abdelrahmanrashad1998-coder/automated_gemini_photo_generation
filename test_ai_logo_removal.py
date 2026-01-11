#!/usr/bin/env python3
"""
AI-powered logo removal using Stable Diffusion Inpainting.
TRUE content-aware fill like Photoshop's generative fill.
QUALITY FOCUSED: 25 steps, 768px processing, guidance 9.0
"""

import sys
import os
import time
import cv2
import numpy as np
from PIL import Image
from diffusers import AutoPipelineForInpainting
import torch

def remove_gemini_logo_ai(image_path, output_path=None):
    """Remove Gemini logo using AI-powered content-aware fill.
    
    Uses Stable Diffusion inpainting model for photorealistic results.
    Preserves original image size and uses a tight mask around the logo.
    OPTIMIZED: Uses fewer steps, memory optimizations, and CPU fallback.
    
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
        
        # Try GPU first, with CPU fallback if OOM
        use_gpu = True
        
        # Check if CUDA/MPS is available for GPU acceleration
        if torch.cuda.is_available():
            device = "cuda"
            dtype = torch.float16
            print("   ⚡ Using CUDA GPU acceleration (float16)")
        elif torch.backends.mps.is_available():
            device = "mps"
            dtype = torch.float32  # MPS has issues with float16, use float32
            print("   ⚡ Using Apple Silicon GPU (float32) with memory optimizations")
        else:
            device = "cpu"
            dtype = torch.float32
            use_gpu = False
            print("   🐌 Using CPU (slower but reliable)")

        
        try:
            # Load the inpainting pipeline with optimizations
            pipe = AutoPipelineForInpainting.from_pretrained(
                "runwayml/stable-diffusion-inpainting",
                torch_dtype=dtype,
                safety_checker=None
            )
            
            if use_gpu:
                pipe = pipe.to(device)
                
                # AGGRESSIVE memory optimizations for MPS/CUDA
                print("   💾 Enabling memory optimizations...")
                pipe.enable_attention_slicing(1)  # Maximum slicing
                pipe.enable_vae_slicing()  # Slice VAE for less memory
                
                # For MPS specifically, enable CPU offloading
                if device == "mps":
                    try:
                        pipe.enable_model_cpu_offload()
                        print("   💾 CPU offloading enabled")
                    except:
                        pass
            
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                print("   ⚠️ GPU out of memory, falling back to CPU...")
                device = "cpu"
                dtype = torch.float32
                use_gpu = False
                
                pipe = AutoPipelineForInpainting.from_pretrained(
                    "runwayml/stable-diffusion-inpainting",
                    torch_dtype=dtype,
                    safety_checker=None
                )
            else:
                raise
        
        print("📂 Loading image...")
        # Load image and preserve original size
        img = Image.open(image_path).convert("RGB")
        original_width, original_height = img.size
        
        print(f"📐 Original image dimensions: {original_width}x{original_height}")
        
        # For large images, process at lower resolution then upscale
        max_dimension = 768  # INCREASED back to 768 for better quality
        needs_resize = max(original_width, original_height) > max_dimension
        
        if needs_resize:
            # Calculate scaling factor
            scale = max_dimension / max(original_width, original_height)
            work_width = int(original_width * scale)
            work_height = int(original_height * scale)
            
            # Make dimensions divisible by 8 (required by model)
            work_width = (work_width // 8) * 8
            work_height = (work_height // 8) * 8
            
            print(f"   📉 Resizing to {work_width}x{work_height} for processing")
            img_work = img.resize((work_width, work_height), Image.Resampling.LANCZOS)
        else:
            work_width = (original_width // 8) * 8
            work_height = (original_height // 8) * 8
            if work_width != original_width or work_height != original_height:
                img_work = img.resize((work_width, work_height), Image.Resampling.LANCZOS)
            else:
                img_work = img
        
        # Smaller, tighter logo area (scaled if image was resized)
        if needs_resize:
            logo_height = int(90 * scale)
            logo_width = int(160 * scale)
        else:
            logo_height = 90
            logo_width = 160
        
        offset_from_bottom = 5
        offset_from_right = 5
        
        # Create mask with working dimensions
        mask = Image.new("L", (work_width, work_height), 0)
        mask_array = np.array(mask)
        
        # Calculate logo region
        mask_top = work_height - logo_height - offset_from_bottom
        mask_bottom = work_height - offset_from_bottom
        mask_left = work_width - logo_width - offset_from_right
        mask_right = work_width - offset_from_right
        
        # Create feathered mask for smoother blending
        core_height = int(logo_height * 0.7)
        core_width = int(logo_width * 0.7)
        
        core_top = work_height - core_height - offset_from_bottom - int((logo_height - core_height) / 2)
        core_bottom = core_top + core_height
        core_left = work_width - core_width - offset_from_right - int((logo_width - core_width) / 2)
        core_right = core_left + core_width
        
        # Full mask area (for feathering)
        mask_array[core_top:core_bottom, core_left:core_right] = 255
        
        # Add feathered edges
        feather_size = min(15, core_height // 4, core_width // 4)
        for i in range(feather_size):
            alpha = int(255 * (i / feather_size))
            if core_left - i - 1 >= mask_left:
                mask_array[core_top:core_bottom, core_left - i - 1] = alpha
            if core_right + i < mask_right:
                mask_array[core_top:core_bottom, core_right + i] = alpha
            if core_top - i - 1 >= mask_top:
                mask_array[core_top - i - 1, core_left:core_right] = alpha
            if core_bottom + i < mask_bottom:
                mask_array[core_bottom + i, core_left:core_right] = alpha
        
        mask = Image.fromarray(mask_array)
        
        print(f"🎯 Logo area (tight): [{core_left}:{core_right}, {core_top}:{core_bottom}]")
        print(f"   Size: {core_width}x{core_height}")
        
        # Progress callback with per-step updates
        num_steps = 25  # INCREASED back to 25 for better quality
        print(f"🎨 Generating AI content-aware fill ({num_steps} steps on {device.upper()})...")
        print()
        
        step_times = []
        
        def progress_callback(step, timestep, latents):
            """Show progress for EVERY step with ETA"""
            current_step = step + 1
            percent = int(current_step / num_steps * 100)
            
            # Calculate ETA
            if len(step_times) > 0:
                avg_step_time = sum(step_times) / len(step_times)
                remaining_steps = num_steps - current_step
                eta_seconds = avg_step_time * remaining_steps
                eta_str = f" | ETA: {int(eta_seconds)}s"
            else:
                eta_str = ""
            
            # Progress bar
            bar_length = 30
            filled = int(bar_length * current_step / num_steps)
            bar = "█" * filled + "░" * (bar_length - filled)
            
            print(f"\r   Step {current_step:2d}/{num_steps} [{bar}] {percent:3d}%{eta_str}", end="", flush=True)
            
            # Track step time
            if hasattr(progress_callback, 'last_time'):
                step_time = time.time() - progress_callback.last_time
                step_times.append(step_time)
            progress_callback.last_time = time.time()
        
        # Initialize timing
        progress_callback.last_time = time.time()
        
        # Start timing AI generation
        gen_start = time.time()
        
        try:
            # Generate inpainting with IMPROVED SETTINGS
            result = pipe(
                prompt="seamless background continuation, photorealistic, high quality, natural lighting, coherent textures",
                negative_prompt="text, logo, watermark, signature, artifacts, distortion, blurry",
                image=img_work,
                mask_image=mask,
                num_inference_steps=num_steps,  # 25 steps for quality
                guidance_scale=9.0,  # INCREASED from 7.5 for stronger prompt adherence
                strength=0.99,  # High strength for complete logo removal
                height=work_height,
                width=work_width,
                callback=progress_callback,
                callback_steps=1  # Update on EVERY step
            ).images[0]
            
            gen_time = time.time() - gen_start
            print(f"\n✓ Done! ({gen_time:.1f}s)")
            
        except RuntimeError as e:
            if "out of memory" in str(e).lower() and use_gpu:
                print("\n   ⚠️ GPU out of memory during generation, retrying on CPU...")
                
                # Clear GPU memory
                del pipe
                if device == "mps":
                    torch.mps.empty_cache()
                elif device == "cuda":
                    torch.cuda.empty_cache()
                
                # Reload on CPU
                pipe = AutoPipelineForInpainting.from_pretrained(
                    "runwayml/stable-diffusion-inpainting",
                    torch_dtype=torch.float32,
                    safety_checker=None
                )
                
                print("   🐌 Retrying on CPU (slower but will work)...")
                print("   Progress: ", end="", flush=True)
                
                gen_start = time.time()
                
                result = pipe(
                    prompt="seamless background, high quality, photorealistic",
                    negative_prompt="text, logo, watermark, signature",
                    image=img_work,
                    mask_image=mask,
                    num_inference_steps=num_steps,
                    guidance_scale=7.5,
                    height=work_height,
                    width=work_width,
                    callback=progress_callback,
                    callback_steps=1
                ).images[0]
                
                gen_time = time.time() - gen_start
                print(f" Done! ({gen_time:.1f}s)")
            else:
                raise
        
        # Upscale back to original size if needed
        if needs_resize or result.size != (original_width, original_height):
            print(f"   📈 Upscaling result back to {original_width}x{original_height}...")
            result = result.resize((original_width, original_height), Image.Resampling.LANCZOS)
        
        # Save result
        result.save(output_path, quality=95)
        print(f"✅ AI content-aware fill complete!")
        print(f"💾 Saved to: {output_path}")
        print(f"📐 Output dimensions: {result.size[0]}x{result.size[1]}")
        
        # Save mask for debugging (scaled to original size for reference)
        mask_path = f"{os.path.splitext(output_path)[0]}_mask.png"
        if needs_resize:
            mask = mask.resize((original_width, original_height), Image.Resampling.NEAREST)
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
    print("🤖 AI CONTENT-AWARE FILL (QUALITY - 25 STEPS, 768PX)")
    print("="*60)
    print(f"📂 Input: {input_path}")
    print()
    
    # Start total timer
    total_start = time.time()
    
    success = remove_gemini_logo_ai(input_path, output_path)
    
    # Calculate total time
    total_time = time.time() - total_start
    
    print("="*60)
    if success:
        print("✅ SUCCESS!")
        print(f"⏱️  Total time: {total_time:.1f} seconds ({total_time/60:.1f} minutes)")
    else:
        print("❌ FAILED!")
    print("="*60 + "\n")
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()

