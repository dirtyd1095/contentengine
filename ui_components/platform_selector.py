from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QComboBox, 
                           QLabel, QLineEdit, QPushButton, QSpinBox, QGroupBox,
                           QCheckBox, QTextEdit, QFrame, QMenu, QAction)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon
from typing import Dict, Any, List
import json
import os
from pathlib import Path
from apple_hig_stylesheet import get_apple_hig_stylesheet


class URLMemoryManager:
    """Manages URL history for each platform"""
    
    def __init__(self, max_urls_per_platform=3):
        self.max_urls = max_urls_per_platform
        self.history_file = Path("url_history.json")
        self.url_history = self.load_history()
    
    def load_history(self) -> Dict[str, List[str]]:
        """Load URL history from JSON file"""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            'youtube': [],
            'twitch': [],
            'tiktok': []
        }
    
    def save_history(self):
        """Save URL history to JSON file"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.url_history, f, indent=2)
        except Exception:
            pass  # Fail silently if we can't save
    
    def add_url(self, platform: str, url: str):
        """Add a URL to the history for a platform"""
        if not url or not url.strip():
            return
            
        platform = platform.lower()
        url = url.strip()
        
        # Initialize platform if it doesn't exist
        if platform not in self.url_history:
            self.url_history[platform] = []
        
        # Remove URL if it already exists (to move it to front)
        if url in self.url_history[platform]:
            self.url_history[platform].remove(url)
        
        # Add to front of list
        self.url_history[platform].insert(0, url)
        
        # Keep only max_urls
        self.url_history[platform] = self.url_history[platform][:self.max_urls]
        
        # Save to file
        self.save_history()
    
    def get_urls(self, platform: str) -> List[str]:
        """Get URL history for a platform"""
        platform = platform.lower()
        return self.url_history.get(platform, [])
    
    def clear_platform_history(self, platform: str):
        """Clear history for a specific platform"""
        platform = platform.lower()
        if platform in self.url_history:
            self.url_history[platform] = []
            self.save_history()


class PlatformSelector(QWidget):
    """Widget for selecting platform and configuring source parameters"""
    
    # Signal emitted when user wants to fetch videos
    fetch_requested = pyqtSignal(str, str, dict)  # platform, source_url, options
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.url_memory = URLMemoryManager()
        self.init_ui()
        self.setup_connections()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(20)
        
        # Platform selection section
        platform_group = QGroupBox("Platform Selection")
        platform_layout = QVBoxLayout()
        
        # Platform dropdown
        platform_select_layout = QHBoxLayout()
        platform_label = QLabel("Platform:")
        platform_label.setProperty("class", "title")
        
        self.platform_combo = QComboBox()
        self.platform_combo.addItems([
            "YouTube Shorts",
            "Twitch Clips", 
            "TikTok Videos"
        ])
        self.platform_combo.setMinimumHeight(40)
        self.platform_combo.currentTextChanged.connect(self.on_platform_changed)
        
        platform_select_layout.addWidget(platform_label)
        platform_select_layout.addWidget(self.platform_combo)
        platform_select_layout.addStretch()
        
        platform_layout.addLayout(platform_select_layout)
        platform_group.setLayout(platform_layout)
        layout.addWidget(platform_group)
        
        # Source configuration section
        self.source_group = QGroupBox("Source Configuration")
        self.source_layout = QVBoxLayout()
        
        # URL input with history (common to all platforms)
        url_layout = QHBoxLayout()
        url_label = QLabel("Source URL:")
        
        # Create combobox for URL with history
        self.url_input = QComboBox()
        self.url_input.setEditable(True)
        self.url_input.setInsertPolicy(QComboBox.NoInsert)
        self.url_input.lineEdit().setPlaceholderText("Enter URL...")
        self.url_input.setMinimumHeight(40)
        self.url_input.setSizePolicy(self.url_input.sizePolicy().horizontalPolicy(), self.url_input.sizePolicy().verticalPolicy())
        
        # History management button
        self.url_history_btn = QPushButton("📝")
        self.url_history_btn.setMaximumWidth(40)
        self.url_history_btn.setMinimumHeight(40)
        self.url_history_btn.setToolTip("URL History & Management")
        self.url_history_btn.clicked.connect(self.show_url_history_menu)
        
        url_layout.addWidget(url_label)
        url_layout.addWidget(self.url_input)
        url_layout.addWidget(self.url_history_btn)
        
        self.source_layout.addLayout(url_layout)
        
        # Platform-specific options container
        self.options_container = QWidget()
        self.options_layout = QVBoxLayout()
        self.options_container.setLayout(self.options_layout)
        self.source_layout.addWidget(self.options_container)
        
        self.source_group.setLayout(self.source_layout)
        layout.addWidget(self.source_group)
        
        # General settings section
        settings_group = QGroupBox("General Settings")
        settings_layout = QVBoxLayout()
        
        # Max videos setting
        max_videos_layout = QHBoxLayout()
        max_videos_label = QLabel("Maximum videos to fetch:")
        self.max_videos_spinner = QSpinBox()
        self.max_videos_spinner.setMinimum(1)
        self.max_videos_spinner.setMaximum(200)
        self.max_videos_spinner.setValue(20)
        self.max_videos_spinner.setMinimumHeight(40)
        
        max_videos_layout.addWidget(max_videos_label)
        max_videos_layout.addWidget(self.max_videos_spinner)
        max_videos_layout.addStretch()
        
        settings_layout.addLayout(max_videos_layout)
        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)
        
        # Fetch button
        button_layout = QHBoxLayout()
        self.fetch_button = QPushButton("Fetch Videos")
        self.fetch_button.setMinimumHeight(50)
        self.fetch_button.setMinimumWidth(200)
        self.fetch_button.clicked.connect(self.on_fetch_clicked)
        
        button_layout.addStretch()
        button_layout.addWidget(self.fetch_button)
        button_layout.addStretch()
        
        layout.addLayout(button_layout)
        
        # Status text area (moved here from main UI)
        self.status_text = QTextEdit()
        self.status_text.setReadOnly(True)
        self.status_text.setMaximumHeight(150)
        self.status_text.setText("Ready to fetch videos.\n\nSelect a platform and enter a source URL above.")
        layout.addWidget(self.status_text)
        
        layout.addStretch()
        
        self.setLayout(layout)
        
        # Apply Apple HIG styling
        self.setStyleSheet(get_apple_hig_stylesheet())
        
        # Initialize with YouTube options
        self.on_platform_changed("YouTube Shorts")
    
    def setup_connections(self):
        """Setup signal connections"""
        pass
    
    def on_platform_changed(self, platform: str):
        """Handle platform selection change"""
        # Clear existing options
        self.clear_options()
        
        # Add platform-specific options
        if platform == "YouTube Shorts":
            self.setup_youtube_options()
        elif platform == "Twitch Clips":
            self.setup_twitch_options()
        elif platform == "TikTok Videos":
            self.setup_tiktok_options()
        
        # Update URL placeholder and load history
        self.update_url_placeholder(platform)
        self.load_url_history_for_platform(platform)
    
    def clear_options(self):
        """Clear all platform-specific options"""
        for i in reversed(range(self.options_layout.count())):
            child = self.options_layout.itemAt(i).widget()
            if child:
                child.deleteLater()
    
    def setup_youtube_options(self):
        """Setup YouTube-specific options"""
        # Shorts only option
        self.youtube_shorts_only = QCheckBox("Shorts only (<=60 seconds)")
        self.youtube_shorts_only.setChecked(True)
        self.options_layout.addWidget(self.youtube_shorts_only)
        
        # Quality preference
        quality_layout = QHBoxLayout()
        quality_label = QLabel("Preferred quality:")
        self.youtube_quality = QComboBox()
        self.youtube_quality.addItems(["Best", "720p", "480p", "360p"])
        self.youtube_quality.setMinimumHeight(35)
        
        quality_layout.addWidget(quality_label)
        quality_layout.addWidget(self.youtube_quality)
        quality_layout.addStretch()
        
        quality_widget = QWidget()
        quality_widget.setLayout(quality_layout)
        self.options_layout.addWidget(quality_widget)
        
        # Add info text
        info_text = QTextEdit()
        info_text.setMaximumHeight(80)
        info_text.setReadOnly(True)
        info_text.setText("YouTube: Supports channels, individual videos, and playlists.\n"
                         "Note: YouTube has rate limiting (~300 videos/hour)")
        info_text.setProperty("class", "info")
        self.options_layout.addWidget(info_text)
    
    def setup_twitch_options(self):
        """Setup Twitch-specific options"""
        # Time range for clips
        time_layout = QHBoxLayout()
        time_label = QLabel("Clip time range:")
        self.twitch_timerange = QComboBox()
        self.twitch_timerange.addItems(["24 hours", "7 days", "30 days", "All time"])
        self.twitch_timerange.setCurrentText("7 days")
        self.twitch_timerange.setMinimumHeight(35)
        
        time_layout.addWidget(time_label)
        time_layout.addWidget(self.twitch_timerange)
        time_layout.addStretch()
        
        time_widget = QWidget()
        time_widget.setLayout(time_layout)
        self.options_layout.addWidget(time_widget)
        
        # Minimum views filter
        views_layout = QHBoxLayout()
        views_label = QLabel("Minimum views:")
        self.twitch_min_views = QSpinBox()
        self.twitch_min_views.setMinimum(0)
        self.twitch_min_views.setMaximum(1000000)
        self.twitch_min_views.setValue(100)
        self.twitch_min_views.setMinimumHeight(35)
        
        views_layout.addWidget(views_label)
        views_layout.addWidget(self.twitch_min_views)
        views_layout.addStretch()
        
        views_widget = QWidget()
        views_widget.setLayout(views_layout)
        self.options_layout.addWidget(views_widget)
        
        # Add info text
        info_text = QTextEdit()
        info_text.setMaximumHeight(80)
        info_text.setReadOnly(True)
        info_text.setText("Twitch: Supports individual clips and channel clips.\n"
                         "Generally reliable with good metadata support.")
        info_text.setProperty("class", "info")
        self.options_layout.addWidget(info_text)
    
    def setup_tiktok_options(self):
        """Setup TikTok-specific options"""
        # Warning about limitations
        warning_text = QTextEdit()
        warning_text.setMaximumHeight(100)
        warning_text.setReadOnly(True)
        warning_text.setText("TikTok Warning: Limited functionality due to anti-bot measures.\n"
                            "- User profiles: Sometimes works (10-20 videos max)\n"
                            "- Hashtags: Very unreliable\n"
                            "- Individual videos: Most reliable\n\n"
                            "Consider using YouTube Shorts or Twitch Clips for better reliability.")
        warning_text.setProperty("class", "warning")
        warning_text.setStyleSheet("QTextEdit { background-color: #fef3c7; border: 2px solid #f59e0b; }")
        self.options_layout.addWidget(warning_text)
    
    def update_url_placeholder(self, platform: str):
        """Update URL input placeholder based on platform"""
        placeholders = {
            "YouTube Shorts": "https://www.youtube.com/@channelname or https://www.youtube.com/watch?v=...",
            "Twitch Clips": "https://www.twitch.tv/channelname or https://clips.twitch.tv/...",
            "TikTok Videos": "https://www.tiktok.com/@username or https://www.tiktok.com/@user/video/..."
        }
        
        self.url_input.lineEdit().setPlaceholderText(placeholders.get(platform, "Enter URL..."))
    
    def on_fetch_clicked(self):
        """Handle fetch button click"""
        platform = self.platform_combo.currentText()
        source_url = self.url_input.currentText().strip()
        
        if not source_url:
            return
        
        # Convert platform display name to internal name for history
        platform_map = {
            "YouTube Shorts": "youtube",
            "Twitch Clips": "twitch",
            "TikTok Videos": "tiktok"
        }
        
        internal_platform = platform_map.get(platform, platform.lower())
        
        # Save URL to history
        self.url_memory.add_url(internal_platform, source_url)
        
        # Refresh the URL dropdown with updated history
        self.load_url_history_for_platform(platform)
        
        # Gather platform-specific options
        options = {
            'max_videos': self.max_videos_spinner.value()
        }
        
        if platform == "YouTube Shorts":
            options['shorts_only'] = self.youtube_shorts_only.isChecked()
            options['quality'] = self.youtube_quality.currentText()
        elif platform == "Twitch Clips":
            options['timerange'] = self.twitch_timerange.currentText()
            options['min_views'] = self.twitch_min_views.value()
        
        # Emit signal to request video fetching
        self.fetch_requested.emit(internal_platform, source_url, options)
    
    def set_loading(self, loading: bool):
        """Set loading state for the fetch button"""
        if loading:
            self.fetch_button.setText("Fetching...")
            self.fetch_button.setEnabled(False)
        else:
            self.fetch_button.setText("Fetch Videos")
            self.fetch_button.setEnabled(True)
    
    def get_current_platform(self) -> str:
        """Get currently selected platform"""
        platform_map = {
            "YouTube Shorts": "youtube",
            "Twitch Clips": "twitch", 
            "TikTok Videos": "tiktok"
        }
        return platform_map.get(self.platform_combo.currentText(), "youtube")
    
    def load_url_history_for_platform(self, platform: str):
        """Load URL history for the current platform"""
        # Convert display name to internal name
        platform_map = {
            "YouTube Shorts": "youtube",
            "Twitch Clips": "twitch", 
            "TikTok Videos": "tiktok"
        }
        
        internal_platform = platform_map.get(platform, platform.lower())
        urls = self.url_memory.get_urls(internal_platform)
        
        # Clear current items and add history
        current_text = self.url_input.currentText()
        self.url_input.clear()
        
        # Add history URLs
        for url in urls:
            self.url_input.addItem(url)
        
        # Restore current text if it wasn't in history
        if current_text and current_text not in urls:
            self.url_input.setCurrentText(current_text)
    
    def show_url_history_menu(self):
        """Show URL history management menu"""
        platform = self.platform_combo.currentText()
        platform_map = {
            "YouTube Shorts": "youtube",
            "Twitch Clips": "twitch", 
            "TikTok Videos": "tiktok"
        }
        
        internal_platform = platform_map.get(platform, platform.lower())
        urls = self.url_memory.get_urls(internal_platform)
        
        # Create context menu
        menu = QMenu(self)
        
        if urls:
            # Add "Recent URLs" header
            header_action = QAction(f"📋 Recent {platform} URLs", self)
            header_action.setEnabled(False)
            menu.addAction(header_action)
            menu.addSeparator()
            
            # Add each URL as clickable action
            for i, url in enumerate(urls, 1):
                # Truncate long URLs for display
                display_url = url if len(url) <= 50 else url[:47] + "..."
                action = QAction(f"{i}. {display_url}", self)
                action.setToolTip(url)  # Full URL on hover
                action.triggered.connect(lambda checked, u=url: self.select_url_from_history(u))
                menu.addAction(action)
            
            menu.addSeparator()
            
            # Clear history option
            clear_action = QAction(f"🗑️ Clear {platform} History", self)
            clear_action.triggered.connect(lambda: self.clear_platform_url_history(internal_platform))
            menu.addAction(clear_action)
        else:
            # No history available
            no_history_action = QAction(f"No {platform} URLs saved yet", self)
            no_history_action.setEnabled(False)
            menu.addAction(no_history_action)
        
        # Show menu at button position
        menu.exec_(self.url_history_btn.mapToGlobal(self.url_history_btn.rect().bottomLeft()))
    
    def select_url_from_history(self, url: str):
        """Select a URL from history"""
        self.url_input.setCurrentText(url)
    
    def clear_platform_url_history(self, platform: str):
        """Clear URL history for current platform"""
        self.url_memory.clear_platform_history(platform)
        self.load_url_history_for_platform(self.platform_combo.currentText())
        
        # Show confirmation
        from PyQt5.QtWidgets import QMessageBox
        QMessageBox.information(self, "History Cleared", f"URL history cleared for {platform.title()}")
    
    def get_current_url(self) -> str:
        """Get the currently entered URL"""
        return self.url_input.currentText().strip()
    
    def update_status(self, message: str):
        """Update status text"""
        self.status_text.setText(message)
    
    def append_status(self, message: str):
        """Append to status text"""
        self.status_text.append(message)
    
    def get_modern_dropdown_styles(self):
        """Get true Apple design system dropdown styling for this component"""
        return """
            QComboBox {
                background-color: #FFFFFF;
                border: 1px solid rgba(0, 0, 0, 0.13);
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 17px;
                color: #1D1D1F;
                min-height: 20px;
                font-weight: 400;
                selection-background-color: #0A84FF;
            }
            
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 24px;
                border: none;
                border-top-right-radius: 6px;
                border-bottom-right-radius: 6px;
                background-color: transparent;
            }
            
            QComboBox::down-arrow {
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDEyIDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xLjUgMi41TDYgN0wxMC41IDIuNSIgc3Ryb2tlPSIjOEU4RTkzIiBzdHJva2Utd2lkdGg9IjEuNSIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+Cjwvc3ZnPgo=);
                width: 12px;
                height: 8px;
            }
            
            QComboBox:hover {
                border-color: rgba(0, 0, 0, 0.2);
                background-color: #FFFFFF;
            }
            
            QComboBox:hover::down-arrow {
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDEyIDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xLjUgMi41TDYgN0wxMC41IDIuNSIgc3Ryb2tlPSIjNDg0ODRBIiBzdHJva2Utd2lkdGg9IjEuNSIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+Cjwvc3ZnPgo=);
            }
            
            QComboBox:focus {
                border-color: #0A84FF;
                outline: none;
                background-color: #FFFFFF;
            }
            
            QComboBox:focus::down-arrow {
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDEyIDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xLjUgMi41TDYgN0wxMC41IDIuNSIgc3Ryb2tlPSIjMEE4NEZGIiBzdHJva2Utd2lkdGg9IjEuNSIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+Cjwvc3ZnPgo=);
            }
            
            QComboBox QAbstractItemView {
                background-color: rgba(255, 255, 255, 0.95);
                border: 1px solid rgba(0, 0, 0, 0.1);
                border-radius: 12px;
                selection-background-color: #0A84FF;
                selection-color: #ffffff;
                padding: 8px;
                outline: none;
                font-size: 17px;
            }
            
            QComboBox QAbstractItemView::item {
                height: 44px;
                padding: 12px 16px;
                border: none;
                border-radius: 8px;
                margin: 2px;
                color: #1D1D1F;
                font-weight: 400;
            }
            
            QComboBox QAbstractItemView::item:hover {
                background-color: rgba(10, 132, 255, 0.1);
                color: #1D1D1F;
            }
            
            QComboBox QAbstractItemView::item:selected {
                background-color: #0A84FF;
                color: #FFFFFF;
            }
            
            QSpinBox {
                background-color: rgba(255, 255, 255, 0.8);
                border: 1px solid rgba(0, 0, 0, 0.1);
                border-radius: 10px;
                padding: 12px 16px;
                font-size: 17px;
                color: #1d1d1f;
                min-height: 22px;
                font-weight: 400;
            }
            
            QSpinBox::up-button, QSpinBox::down-button {
                subcontrol-origin: border;
                subcontrol-position: top right;
                width: 32px;
                border: none;
                background-color: rgba(0, 0, 0, 0.05);
            }
            
            QSpinBox::up-button {
                border-top-right-radius: 10px;
                border-bottom: 1px solid rgba(0, 0, 0, 0.1);
            }
            
            QSpinBox::down-button {
                border-bottom-right-radius: 10px;
            }
            
            
            QSpinBox:hover {
                border-color: rgba(10, 132, 255, 0.3);
                background-color: rgba(255, 255, 255, 0.9);
            }
            
            QSpinBox:hover::up-button, QSpinBox:hover::down-button {
                background-color: rgba(0, 0, 0, 0.08);
            }
            
            
            QSpinBox:focus {
                border-color: #0A84FF;
                outline: none;
                background-color: rgba(255, 255, 255, 1.0);
            }
            
            QSpinBox:focus::up-button, QSpinBox:focus::down-button {
                background-color: rgba(10, 132, 255, 0.1);
            }
            
        """