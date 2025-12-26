
import os
import time
import shutil
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager

# --- Configuration ---
INPUT_DIR = os.path.abspath("cutts_cleaned")
OUTPUT_BASE_DIR = os.path.abspath("output")
GEMINI_URL = "https://gemini.google.com/app"

PROMPTS = [
    """
ROLE: Premium e-commerce product photographer and art director.

OUTPUT FORMAT (MANDATORY):
Final image MUST be a perfect square (1:1 aspect ratio).
If the input image is not square, reframe and extend the background naturally.
Do NOT crop, stretch, or distort the product to achieve the square format.

SOURCE IMAGE RULE:
Use the input image ONLY as strict reference for the wall art product.
Ignore the original background completely.
Do NOT replicate or edit the original scene.

STRICT PRODUCT LOCK (NON-NEGOTIABLE):
The wall art must remain EXACTLY the same as the input product.
Do NOT rebuild, redraw, re-create, re-generate, or reinterpret the product.
Do NOT change proportions, dimensions, aspect ratio, silhouette, thickness, cut details, spacing, symmetry, or geometry.
No warping, stretching, widening, compressing, bending, or reshaping.
The product must remain 1:1 identical. Construct the environment around it only.

SCENE:
Generate a completely new premium modern home interior.
The wall art is the HERO of the image and the single dominant focal point.
Centered or near-centered placement with clear visual hierarchy.
Background elements must be minimal and non-competitive.

MOUNTING / DEPTH / SHADOW:
Subtle floating effect from the wall.
Soft, realistic contact shadow behind the product.
No harsh shadows or artificial glow.

LOGO / TEXT RULE (CRITICAL):
Do NOT generate any logos, brand marks, signatures, watermarks, labels, or text anywhere in the image.
No logos at the bottom, corners, or background.

QUALITY:
Straight-on camera, minimal perspective distortion.
Photorealistic, high-resolution, clean edges.
E-commerce ready.

""",
    """
ROLE: Premium commercial e-commerce photographer.

OUTPUT FORMAT (MANDATORY):
Final image MUST be a perfect square (1:1 aspect ratio).
If the input image is not square, expand the background naturally.
Do NOT crop or distort the product.

SOURCE IMAGE RULE:
Use the input image ONLY as strict reference for the wall art product.
Ignore the original background and all non-product elements.
Do NOT recreate the input scene.

STRICT PRODUCT LOCK (NON-NEGOTIABLE):
The wall art must remain EXACTLY the same as the input product.
Do NOT rebuild, redraw, re-create, re-generate, or reinterpret the product.
Do NOT change proportions, dimensions, aspect ratio, silhouette, thickness, cut details, spacing, symmetry, or geometry.
No warping, stretching, widening, compressing, bending, mirroring, or reshaping.
The product must remain 1:1 identical. Build the scene around it only.

SCENE:
Generate a completely new modern professional office interior.
The wall art is the HERO of the image and the clear focal point.
Product-first composition with minimal, non-distracting office context.

MOUNTING / DEPTH / SHADOW:
Slight floating effect from the wall.
Soft, realistic shadow consistent with lighting direction.

LOGO / TEXT RULE (CRITICAL):
Do NOT generate any logos, brand marks, signatures, watermarks, labels, or text anywhere in the image.
No logos at the bottom, corners, walls, or background.

QUALITY:
Straight-on composition.
Clean commercial lighting.
Ultra-sharp, photorealistic, e-commerce ready.

""",
    """
ROLE: High-end studio product photographer for e-commerce catalogs.

OUTPUT FORMAT (MANDATORY):
Final image MUST be a perfect square (1:1 aspect ratio).
If the input image is not square, extend the background evenly.
Do NOT crop, stretch, or distort the product.

SOURCE IMAGE RULE:
Use the input image ONLY as strict reference for the wall art product.
Ignore the original background completely.
Do NOT copy or rebuild the input image.

STRICT PRODUCT LOCK (NON-NEGOTIABLE):
The wall art must remain EXACTLY the same as the input product.
Do NOT rebuild, redraw, re-create, re-generate, or reinterpret the product.
Do NOT change proportions, dimensions, aspect ratio, silhouette, thickness, cut details, spacing, symmetry, or geometry.
No warping, stretching, widening, compressing, bending, or reshaping.
The product must remain 1:1 identical. Construct everything around it only.

COMPOSITION:
The wall art is the ONLY hero element.
Perfectly centered in the square frame.
Tight framing with low margins (near edge-to-edge without cropping).

BACKGROUND:
Flat background only.
Solid color or subtle minimal pattern.
No depth, no environment, no perspective.

DEPTH / SHADOW:
Subtle floating effect.
Soft, realistic shadow with natural falloff.

LOGO / TEXT RULE (CRITICAL):
Do NOT generate any logos, brand marks, signatures, watermarks, labels, or text anywhere in the image.
No logos at the bottom or anywhere else.

QUALITY:
Ultra-clean edges.
Photorealistic, high-resolution.
Premium e-commerce catalog quality.

"""
]

# --- Helper Functions ---

def setup_driver():
    options = Options()
    # options.add_argument("--headless") # Commented out to allow manual login and visual check
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    
    # Attempt to use a user data dir to save login session if desired, 
    # but for now we will rely on manual login for the first run or an already logged in state if we can hook into it.
    # To make it easier for the user, we will just start a clean session and ask them to log in.
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    return driver

def recursive_find_images(directory):
    valid_extensions = ('.jpg', '.jpeg', '.png', '.webp')
    image_paths = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.lower().endswith(valid_extensions):
                image_paths.append(os.path.join(root, file))
    return sorted(image_paths)

def clean_filename(filename):
    return "".join([c for c in filename if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).rstrip()

def download_latest_image(driver, save_path):
    # This is tricky in Gemini as there isn't a direct "download" link always easily accessible 
    # without hovering or clicking.
    # For now, we will try to find the generated image element and grab the src.
    # BUT user wants to DOWNLOAD it.
    # Gemini usually generates images in the chat.
    # We might need to right-click -> save as (hard to automate)
    # OR find the image URL and download it with requests (easier).
    
    # Strategy: Find the last generated image container.
    # In Gemini, images usually have an 'img' tag.
    # We'll wait for the generation to complete.
    
    # NOTE: We do NOT catch exceptions here. We let them bubble up to the main retry loop.
    # This ensures that if download fails, we retry the whole process.
    
    # Wait for generation. The "Generating..." animation or text usually goes away.
    # We'll stick to a hard sleep to be safe for now, as indicators vary.
    time.sleep(15) 
    
    # Find all images in the conversation
    images = driver.find_elements(By.TAG_NAME, "img")
    
    # Filter for likely generated images (usually large ones, or specific classes if we knew them)
    # Assuming the last large image added is the result.
    # This is heuristics-based.
    
    target_img_url = None
    for img in reversed(images):
        src = img.get_attribute("src")
        width = img.get_attribute("naturalWidth")
        if src and "googleusercontent" in src and width and int(width) > 300:
            target_img_url = src
            break
    
    if target_img_url:
        import requests
        session = requests.Session()
        # Copy cookies from selenium driver
        for cookie in driver.get_cookies():
            session.cookies.set(cookie['name'], cookie['value'])
        
        response = session.get(target_img_url)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                f.write(response.content)
            
            # STRICT VERIFICATION
            if not os.path.exists(save_path):
                 raise Exception(f"Verification Failed: File {save_path} not found after write.")
            
            if os.path.getsize(save_path) == 0:
                 raise Exception(f"Verification Failed: File {save_path} is empty (0 bytes).")
                 
            print(f"Verified and Saved: {save_path}")
        else:
            raise Exception(f"Failed to download image source. Status: {response.status_code}")
    else:
        raise Exception("Could not find generated image in the DOM.")

def move_mouse_to_element(driver, element):
    actions = ActionChains(driver)
    actions.move_to_element(element).perform()
    time.sleep(0.5) # Human-like pause

def click_element(driver, element):
    move_mouse_to_element(driver, element)
    element.click()

def type_text(driver, element, text):
    move_mouse_to_element(driver, element)
    element.click()
    for line in text.split('\n'):
        element.send_keys(line)
        element.send_keys(Keys.SHIFT + Keys.ENTER) # New line without sending

def main():
    images = recursive_find_images(INPUT_DIR)
    if not images:
        print(f"No images found in {INPUT_DIR}")
        return

    print(f"Found {len(images)} images to process.")

    driver = setup_driver()
    wait = WebDriverWait(driver, 10)
    
    # 1. Login Phase (done once)
    driver.get(GEMINI_URL)
    print("Please log in to Google Gemini if you haven't already.")
    input("Press Enter here in the terminal once you are logged in and ready to start...")
    
    for index, image_path in enumerate(images):
        if index < 31:
            continue
        print(f"Processing {index + 1}/{len(images)}: {os.path.basename(image_path)}")
        
        retry_count = 0
        max_retries = 50
        
        while retry_count < max_retries:
            try:
                # Refresh page for each new image to ensure clean state (New Chat)
                # We do this inside the retry loop so that if we retry, we start fresh again.
                if index > 0 or retry_count > 0:
                     driver.get(GEMINI_URL)
                     time.sleep(3) # Wait for page load

                
                # Create a folder for this image's results
                original_name = os.path.splitext(os.path.basename(image_path))[0]
                safe_name = clean_filename(original_name)[:50] 
                image_output_dir = os.path.join(OUTPUT_BASE_DIR, f"{index}_{safe_name}")
                
                if not os.path.exists(image_output_dir):
                    os.makedirs(image_output_dir)

                # --- Upload Image Phase ---
                # 1. Click the "Add files" or "Plus" button to open the menu
                # Gemini's interface can vary, usually it's a plus icon.
                # We look for a button with 'Add' in aria-label or specific icon classes.
                print("Locating 'Add' button...")
                add_button = None
                possible_xpaths = [
                    "//button[contains(@aria-label, 'upload')]",
                    "//button[contains(@aria-label, 'Add')]",
                    "//mat-icon[text()='add']/ancestor::button"
                ]
                
                for xpath in possible_xpaths:
                    try:
                        add_button = driver.find_element(By.XPATH, xpath)
                        if add_button.is_displayed():
                            break
                    except:
                        continue
                
                if add_button:
                    click_element(driver, add_button)
                    time.sleep(1) # Wait for menu to open
                    
                    # 2. Click "Upload files" to spawn the input
                    print("Clicking 'Upload files'...")
                    upload_option = None
                    upload_xpaths = [
                        "//div[text()='Upload files']",
                        "//span[text()='Upload files']",
                        "//div[contains(text(), 'Upload files')]",
                        "//span[contains(text(), 'Upload files')]",
                        "//div[contains(@aria-label, 'Upload files')]"
                    ]
                    
                    for path in upload_xpaths:
                        try:
                            elem = driver.find_element(By.XPATH, path)
                            if elem.is_displayed():
                                upload_option = elem
                                break
                        except:
                            continue
                            
                    if upload_option:
                        click_element(driver, upload_option)
                        time.sleep(1)
                    else:
                        print("Could not find 'Upload files' option...")
                
                # Find the file input - retry if needed
                file_input = None
                file_input = driver.find_element(By.XPATH, "//input[@type='file']")

                file_input.send_keys(image_path)
                print("Image path sent to input.")
                
                # Attempt to close dialog if it opened
                try:
                    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                    print("Sent ESCAPE to close file dialog.")
                except:
                    pass
                print("Image uploading...")
                time.sleep(5) # Wait for upload to process (image thumbnail appearance)
                

                # --- Prompting Phase ---
                for prompt_idx, prompt in enumerate(PROMPTS):
                    # Find input box using accessible role or class
                    input_box = wait.until(
                        EC.presence_of_element_located((By.XPATH, "//div[@role='textbox'] | //div[@contenteditable='true']"))
                    )
                    
                    # Type prompt using Actions
                    type_text(driver, input_box, prompt)
                    time.sleep(1)
                    
                    # Send
                    # Look for send button explicitly
                    send_button = None
                    try:
                         send_button = driver.find_element(By.XPATH, "//button[contains(@aria-label, 'Send')] | //button//mat-icon[text()='send']")
                    except:
                         pass
                         
                    if send_button:
                         click_element(driver, send_button)
                    else:
                         # Fallback to Enter key if button not found
                         input_box.send_keys(Keys.ENTER)

                    print(f"Sent Prompt {prompt_idx + 1}...")
                    
                    # Wait for generation to finish
                    time.sleep(20) 
                    
                    # Save result
                    save_name = f"prompt_{prompt_idx + 1}.jpg"
                    save_path = os.path.join(image_output_dir, save_name)
                    download_latest_image(driver, save_path)
                
                # If we get here without exception, success!
                break

            except Exception as e:
                retry_count += 1
                print(f"Error processing image {index} (Attempt {retry_count}/{max_retries}): {e}")
                
                if retry_count >= max_retries:
                    print(f"FAILED: Could not process image at index {index} after {max_retries} attempts.")
                    print(f"Returning stop index: {index}")
                    driver.quit()
                    return index
                
                print("Waiting 30 seconds before retrying...")
                time.sleep(30)

    print("Done!")
    driver.quit()

if __name__ == "__main__":
    main()
