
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
Use the wall art from the input image ONLY as design reference.
Ignore the original image completely.
Generate a completely new home interior scene.

The metal wall art is the HERO of the image.
Mounted slightly off the wall with subtle depth.
Soft realistic shadow behind the product.

Minimal modern home interior.
Very few background elements.
No visual competition with the wall art.
No logos, no text.

Ultra realistic, premium interior photography.
""",
    """
Use the input image ONLY to identify the wall art design.
Ignore everything else.
Generate a completely new office interior.

The metal wall art is the HERO of the image.
Centered composition.
Slight floating effect with soft shadow.

Clean professional background.
Minimal furniture.
No distractions.
No logos.

Photorealistic, premium commercial photography.
""",
    """
Use the wall art from the input image as reference only.
Generate a new studio product scene.

The metal wall art is the ONLY hero element.
Pure white background.
Centered composition.
Floating effect with soft realistic shadow.

No other objects.
No logos.
Ultra sharp, premium product photography.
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
    
    try:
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
                print(f"Saved: {save_path}")
            else:
                print(f"Failed to download image source. Status: {response.status_code}")
        else:
            print("Could not find generated image.")

    except Exception as e:
        print(f"Error downloading image: {e}")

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
    driver.get(GEMINI_URL)

    print("Please log in to Google Gemini if you haven't already.")
    input("Press Enter here in the terminal once you are logged in and ready to start...")

    # Create base output directory
    if not os.path.exists(OUTPUT_BASE_DIR):
        os.makedirs(OUTPUT_BASE_DIR)

    wait = WebDriverWait(driver, 10)

    for index, image_path in enumerate(images):
        print(f"Processing {index + 1}/{len(images)}: {os.path.basename(image_path)}")
        
        # Create a folder for this image's results
        original_name = os.path.splitext(os.path.basename(image_path))[0]
        safe_name = clean_filename(original_name)[:50] 
        image_output_dir = os.path.join(OUTPUT_BASE_DIR, f"{index}_{safe_name}")
        
        if not os.path.exists(image_output_dir):
            os.makedirs(image_output_dir)

        # --- Upload Image Phase ---
        try:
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
            
            file_input = None
            if add_button:
                click_element(driver, add_button)
                time.sleep(1) # Wait for menu to open
                
                # Check if input is already available (avoiding dialog)
                try:
                    file_input = driver.find_element(By.XPATH, "//input[@type='file']")
                except:
                    pass
                
                if not file_input:
                    # 2. Click "Upload files" to spawn the input
                    print("Input not found, clicking 'Upload files'...")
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
            if not file_input:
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
            
        except Exception as e:
            print(f"Error uploading image: {e}")
            # If upload fails, we can't proceed with this image effectively
            continue

        # --- Prompting Phase ---
        for prompt_idx, prompt in enumerate(PROMPTS):
            try:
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
                
            except Exception as e:
                print(f"Error during prompt {prompt_idx + 1}: {e}")

    print("Done!")
    driver.quit()

if __name__ == "__main__":
    main()
