# Quick Start Guide

## ⚡ Fast Setup (3 Steps)

### 1️⃣ Set Up Google API Credentials

```bash
# Follow the detailed guide:
open SETUP_GOOGLE_API.md
```

Or go to: https://console.cloud.google.com/
- Create project
- Enable Drive & Sheets APIs
- Create OAuth Desktop credentials
- Download as `credentials.json`

### 2️⃣ Configure Drive Folder

1. Go to Google Drive: https://drive.google.com
2. Create a folder for your images
3. Copy the folder ID from URL:
   ```
   https://drive.google.com/drive/folders/ABC123XYZ
                                          ⬆️ This is the ID
   ```
4. Edit `gemini_auto.py` line 19:
   ```python
   DRIVE_FOLDER_ID = "ABC123XYZ"  # Paste your ID here
   ```

### 3️⃣ Run the Script

```bash
source venv/bin/activate
python gemini_auto.py
```

First run: Browser opens for Google OAuth → Sign in → Grant permissions

---

## 📊 What It Does

For each product image:
- ✅ Generates **9 variations** (3 prompts × 3 variations each)
- ✅ Uploads to **Google Drive**
- ✅ Updates **Google Sheet** with links
- ✅ Preserves your **old_image** link (never modified)
- ✅ **Deletes local files** after upload (saves space)

---

## 📋 Required Files Checklist

- [ ] `credentials.json` - Download from Google Cloud Console
- [ ] `DRIVE_FOLDER_ID` - Set in `gemini_auto.py` line 19
- [ ] Google Sheet - Confirm structure matches (see below)

---

## 📄 Google Sheet Structure

Your sheet should have these columns:

```
| A           | B           | C         | D-L (9 columns)     |
|-------------|-------------|-----------|---------------------|
| Product     | Description | old_image | New image links     |
| Name        |             | (SAFE)    | (Auto-populated)    |
```

Column C will **NEVER** be modified! ✅

---

## 🧪 Test First!

Before processing all images, test with one:

1. Edit `gemini_auto.py` line 269:
   ```python
   if index < 0:    # Process only first image
       continue
   if index > 0:    # Stop after first
       break
   ```

2. Run and verify:
   - 9 images in Drive folder
   - Sheet updated with 9 links
   - old_image link unchanged

---

## 🔧 Help

Run configuration checker:
```bash
python3 config_helper.py
```

Read full walkthrough:
```bash
open walkthrough.md
```

Or check: `/Users/home/.gemini/antigravity/brain/c800a459-d67b-4617-b0fd-595eee1fc27a/walkthrough.md`

---

## ⚠️ Common Issues

**"credentials.json not found"**
→ Download from Google Cloud Console

**"DRIVE_FOLDER_ID is not set"**
→ Edit gemini_auto.py line 19

**"Product not found in sheet"**
→ Ensure Column A names match image filenames

**"Insufficient Permission"**
→ Delete `token.pickle` and re-run to re-authenticate

---

## 🎯 Current Status

- ✅ Dependencies installed
- ✅ Code updated with all features
- ⚠️ **TODO**: Set DRIVE_FOLDER_ID
- ⚠️ **TODO**: Create credentials.json
- ⚠️ **TODO**: Test with one product

Your spreadsheet: [Open Sheet](https://docs.google.com/spreadsheets/d/1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik/edit?usp=sharing)
