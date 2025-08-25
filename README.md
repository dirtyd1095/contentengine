# Multi-Platform Video Downloader

A modern video downloader application supporting YouTube, Twitch, and TikTok with Apple's design system.

## Quick Start

To launch the application, run:

```bash
python main.py
```

This is the **primary entry point** for the application.

## Application Structure

### Main Application Files
- **`main.py`** - Primary launcher (START HERE)
- **`enhanced_clipper_ui.py`** - Main UI with Apple design system
- **`enhanced_video_processor.py`** - Core video processing engine
- **`platform_extractors.py`** - Platform-specific video extractors

### UI Components
- **`ui_components/platform_selector.py`** - Platform selection widget
- **`ui_components/video_selection_widget.py`** - Video selection and download interface

### Search Functionality
- **`search_ui.py`** - Multi-platform search interface
- **`platform_specific_search_ui.py`** - Platform-specific search
- **`search_enhanced_extractors.py`** - Enhanced search extractors

### Specialized Tools
- **`clipper_ai.py`** - TikTok hashtag clipper (specialized tool)

### Development Files
- **`Test/`** - Contains all test files and development utilities

## Features

- **Multi-Platform Support**: YouTube Shorts, Twitch Clips, TikTok Videos
- **Apple Design System**: Modern, consistent UI following Apple's design guidelines
- **Batch Download**: Select and download multiple videos
- **Quality Options**: Choose video quality and format preferences
- **Search Functionality**: Find videos across multiple platforms
- **Progress Tracking**: Real-time download progress and status

## System Requirements

- Python 3.7+
- PyQt5
- yt-dlp
- Internet connection

## Usage

1. Launch the application: `python main.py`
2. Select your preferred platform (YouTube, Twitch, or TikTok)
3. Enter a URL or search terms
4. Select videos to download
5. Choose download location and quality
6. Start download

## File Organization

The project is organized for clarity:
- **Root directory**: Main application files only
- **`ui_components/`**: Reusable UI components
- **`Test/`**: Development and testing files
- **`downloads/`**: Default download location
- **Documentation**: Markdown files for project information