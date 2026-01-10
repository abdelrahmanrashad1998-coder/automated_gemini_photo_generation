# Google API Setup Guide

## Prerequisites
- A Google account
- Access to Google Cloud Console

## Step-by-Step Setup

### 1. Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click on the project dropdown at the top
3. Click "New Project"
4. Enter a project name (e.g., "Gemini Automation")
5. Click "Create"

### 2. Enable Required APIs

1. In your project, go to "APIs & Services" > "Library"
2. Search for "Google Drive API" and click "Enable"
3. Search for "Google Sheets API" and click "Enable"

### 3. Create OAuth 2.0 Credentials

1. Go to "APIs & Services" > "Credentials"
2. Click "Create Credentials" > "OAuth client ID"
3. If prompted, configure the OAuth consent screen:
   - Choose "External" user type
   - Fill in app name (e.g., "Gemini Automation")
   - Add your email as developer contact
   - Click "Save and Continue" through the scopes and test users sections
4. Back in "Create OAuth client ID":
   - Application type: "Desktop app"
   - Name: "Gemini Automation Desktop"
   - Click "Create"
5. Download the credentials JSON file
6. Rename it to `credentials.json`
7. Place it in the same directory as `gemini_auto.py`

### 4. First Run Authentication

When you run the script for the first time:
1. A browser window will open automatically
2. Sign in with your Google account
3. Grant access to Google Drive and Google Sheets
4. A `token.pickle` file will be created in the same directory
5. Future runs will use this token automatically

### 5. Configure the Script

Edit the configuration section in `gemini_auto.py`:

```python
# Google Configuration
SPREADSHEET_ID = "YOUR_SPREADSHEET_ID_HERE"  # From the sheet URL
DRIVE_FOLDER_ID = "YOUR_FOLDER_ID_HERE"      # From Drive folder URL
```

#### Finding the Spreadsheet ID:
From: `https://docs.google.com/spreadsheets/d/1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik/edit`
The ID is: `1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik`

#### Finding the Drive Folder ID:
From: `https://drive.google.com/drive/folders/ABC123XYZ`
The ID is: `ABC123XYZ`

## Troubleshooting

**Error: "The file token.pickle is missing or invalid"**
- Delete `token.pickle` and run again to re-authenticate

**Error: "Access blocked: This app's request is invalid"**
- Make sure you've configured the OAuth consent screen
- Add your email to test users if using external user type

**Error: "Insufficient Permission"**
- Delete `token.pickle` and re-authenticate
- Make sure you granted all requested permissions
