import sys
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                           QWidget, QPushButton, QLabel, QLineEdit, QComboBox, 
                           QSpinBox, QGroupBox, QScrollArea, QFrame, QCheckBox,
                           QProgressBar, QTextEdit, QSplitter, QTabWidget,
                           QGridLayout, QMessageBox, QFileDialog, QSlider,
                           QDateEdit, QSpacerItem, QSizePolicy)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QDate, QTimer, QSize
from PyQt5.QtGui import QFont, QPixmap
from apple_hig_stylesheet import get_apple_hig_stylesheet

from search_enhanced_extractors import (SearchEnhancedYouTubeExtractor, 
                                      SearchEnhancedTwitchExtractor,
                                      SearchEnhancedTikTokExtractor, 
                                      SearchCriteria)
from platform_extractors import VideoInfo
from ui_components.video_selection_widget import ThumbnailLoader, VideoItem
from enhanced_video_processor import EnhancedVideoProcessor

import threading
from typing import List, Dict, Any, Optional
import requests
from io import BytesIO


class MultiPlatformSearchThread(QThread):
    """Thread for searching across multiple platforms simultaneously"""
    
    platform_results = pyqtSignal(str, list)  # platform_name, videos
    search_complete = pyqtSignal()
    progress_update = pyqtSignal(str, str)  # platform, message
    error_occurred = pyqtSignal(str, str)  # platform, error
    
    def __init__(self, criteria: SearchCriteria, enabled_platforms: List[str]):
        super().__init__()
        self.criteria = criteria
        self.enabled_platforms = enabled_platforms
        self.should_stop = False
        
        # Initialize extractors
        self.extractors = {
            'youtube': SearchEnhancedYouTubeExtractor(),
            'twitch': SearchEnhancedTwitchExtractor(),
            'tiktok': SearchEnhancedTikTokExtractor()
        }
    
    def run(self):
        """Search all enabled platforms concurrently"""
        threads = []
        
        # Start search for each platform
        for platform in self.enabled_platforms:
            if platform in self.extractors and not self.should_stop:
                thread = threading.Thread(
                    target=self._search_platform, 
                    args=(platform,)
                )
                thread.daemon = True
                thread.start()
                threads.append(thread)
        
        # Wait for all searches to complete
        for thread in threads:
            thread.join()
        
        if not self.should_stop:
            self.search_complete.emit()
    
    def _search_platform(self, platform: str):
        """Search a specific platform"""
        try:
            self.progress_update.emit(platform, f"🔍 Searching {platform.upper()}...")
            
            extractor = self.extractors[platform]
            
            if hasattr(extractor, 'search_videos'):
                videos = extractor.search_videos(self.criteria)
            else:
                # Fallback for platforms without search
                videos = []
            
            if not self.should_stop:
                self.platform_results.emit(platform, videos)
                self.progress_update.emit(platform, f"✅ Found {len(videos)} videos")
                
        except Exception as e:
            if not self.should_stop:
                self.error_occurred.emit(platform, str(e))
    
    def stop(self):
        """Stop the search operation"""
        self.should_stop = True


class SearchCriteriaWidget(QWidget):
    """Widget for configuring search criteria"""
    
    search_requested = pyqtSignal(object, list)  # SearchCriteria, enabled_platforms
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(20)
        
        # Title
        title = QLabel("🔍 Multi-Platform Search")
        title.setProperty("class", "section-title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Platform selection
        platform_group = QGroupBox("Platforms to Search")
        platform_layout = QVBoxLayout()
        
        self.youtube_check = QCheckBox("📺 YouTube Shorts")
        self.youtube_check.setChecked(True)
        self.twitch_check = QCheckBox("🎮 Twitch Clips")  
        self.twitch_check.setChecked(True)
        self.tiktok_check = QCheckBox("🎵 TikTok Videos")
        self.tiktok_check.setChecked(False)  # Default off due to limitations
        
        platform_layout.addWidget(self.youtube_check)
        platform_layout.addWidget(self.twitch_check)
        platform_layout.addWidget(self.tiktok_check)
        
        # Add platform notes
        notes_text = QTextEdit()
        notes_text.setMaximumHeight(80)
        notes_text.setReadOnly(True)
        notes_text.setText("💡 YouTube: Best for trending shorts\n"
                          "🎮 Twitch: Great for gaming clips\n" 
                          "⚠️  TikTok: Limited due to restrictions")
        notes_text.setProperty("class", "info")
        platform_layout.addWidget(notes_text)
        
        platform_group.setLayout(platform_layout)
        layout.addWidget(platform_group)
        
        # Search criteria
        criteria_group = QGroupBox("Search Criteria")
        criteria_layout = QVBoxLayout()
        
        # Keywords
        keywords_layout = QHBoxLayout()
        keywords_label = QLabel("Keywords:")
        self.keywords_input = QLineEdit()
        self.keywords_input.setPlaceholderText("gaming, funny, tutorial (comma-separated)")
        keywords_layout.addWidget(keywords_label)
        keywords_layout.addWidget(self.keywords_input)
        criteria_layout.addLayout(keywords_layout)
        
        # Category
        category_layout = QHBoxLayout()
        category_label = QLabel("Category:")
        self.category_combo = QComboBox()
        self.category_combo.addItems([
            "Any", "Gaming", "Music", "Comedy", "Education", 
            "Tech", "Lifestyle", "Sports", "News"
        ])
        category_layout.addWidget(category_label)
        category_layout.addWidget(self.category_combo)
        category_layout.addStretch()
        criteria_layout.addLayout(category_layout)
        
        # Duration filter
        duration_layout = QVBoxLayout()
        duration_label = QLabel("Duration Filter:")
        duration_controls = QHBoxLayout()
        
        self.duration_min_spin = QSpinBox()
        self.duration_min_spin.setRange(0, 3600)
        self.duration_min_spin.setSuffix("s")
        self.duration_min_spin.setValue(0)
        
        duration_to_label = QLabel("to")
        
        self.duration_max_spin = QSpinBox()
        self.duration_max_spin.setRange(0, 3600) 
        self.duration_max_spin.setSuffix("s")
        self.duration_max_spin.setValue(60)  # Default to shorts
        
        duration_controls.addWidget(QLabel("Min:"))
        duration_controls.addWidget(self.duration_min_spin)
        duration_controls.addWidget(duration_to_label)
        duration_controls.addWidget(QLabel("Max:"))
        duration_controls.addWidget(self.duration_max_spin)
        duration_controls.addStretch()
        
        duration_layout.addWidget(duration_label)
        duration_layout.addLayout(duration_controls)
        criteria_layout.addLayout(duration_layout)
        
        # View count filter
        views_layout = QHBoxLayout()
        views_label = QLabel("Min Views:")
        self.views_spin = QSpinBox()
        self.views_spin.setRange(0, 10000000)
        self.views_spin.setValue(1000)
        self.views_spin.setSingleStep(1000)
        views_layout.addWidget(views_label)
        views_layout.addWidget(self.views_spin)
        views_layout.addStretch()
        criteria_layout.addLayout(views_layout)
        
        # Max results per platform
        results_layout = QHBoxLayout()
        results_label = QLabel("Results per platform:")
        self.results_spin = QSpinBox()
        self.results_spin.setRange(5, 100)
        self.results_spin.setValue(20)
        results_layout.addWidget(results_label)
        results_layout.addWidget(self.results_spin)
        results_layout.addStretch()
        criteria_layout.addLayout(results_layout)
        
        # Sort by
        sort_layout = QHBoxLayout()
        sort_label = QLabel("Sort by:")
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Relevance", "Views", "Date", "Duration"])
        sort_layout.addWidget(sort_label)
        sort_layout.addWidget(self.sort_combo)
        sort_layout.addStretch()
        criteria_layout.addLayout(sort_layout)
        
        criteria_group.setLayout(criteria_layout)
        layout.addWidget(criteria_group)
        
        # Search button
        button_layout = QHBoxLayout()
        self.search_btn = QPushButton("🔍 Search All Platforms")
        self.search_btn.setMinimumHeight(50)
        self.search_btn.setMinimumWidth(200)
        self.search_btn.clicked.connect(self.on_search_clicked)
        
        button_layout.addStretch()
        button_layout.addWidget(self.search_btn)
        button_layout.addStretch()
        
        layout.addLayout(button_layout)
        
        # Quick search buttons
        quick_layout = QHBoxLayout()
        quick_label = QLabel("Quick Searches:")
        quick_layout.addWidget(quick_label)
        
        quick_buttons = [
            ("🎮 Gaming", "gaming"),
            ("😂 Funny", "funny, comedy"),
            ("📚 Tutorials", "tutorial, howto"),
            ("🎵 Music", "music, song"),
            ("🏃 Fitness", "workout, fitness")
        ]
        
        for btn_text, keywords in quick_buttons:
            btn = QPushButton(btn_text)
            btn.setMaximumWidth(80)
            btn.clicked.connect(lambda checked, kw=keywords: self.set_quick_search(kw))
            quick_layout.addWidget(btn)
        
        quick_layout.addStretch()
        layout.addLayout(quick_layout)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def set_quick_search(self, keywords: str):
        """Set keywords for quick search"""
        self.keywords_input.setText(keywords)
        self.on_search_clicked()
    
    def on_search_clicked(self):
        """Handle search button click"""
        # Get enabled platforms
        enabled_platforms = []
        if self.youtube_check.isChecked():
            enabled_platforms.append('youtube')
        if self.twitch_check.isChecked():
            enabled_platforms.append('twitch')
        if self.tiktok_check.isChecked():
            enabled_platforms.append('tiktok')
        
        if not enabled_platforms:
            QMessageBox.warning(self, "No Platforms", "Please select at least one platform to search.")
            return
        
        keywords_text = self.keywords_input.text().strip()
        if not keywords_text:
            QMessageBox.warning(self, "No Keywords", "Please enter search keywords.")
            return
        
        # Parse keywords
        keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
        
        # Create search criteria
        criteria = SearchCriteria(
            keywords=keywords,
            category=self.category_combo.currentText() if self.category_combo.currentText() != "Any" else None,
            duration_min=self.duration_min_spin.value() if self.duration_min_spin.value() > 0 else None,
            duration_max=self.duration_max_spin.value() if self.duration_max_spin.value() > 0 else None,
            view_count_min=self.views_spin.value() if self.views_spin.value() > 0 else None,
            max_results=self.results_spin.value(),
            sort_by=self.sort_combo.currentText().lower()
        )
        
        self.search_requested.emit(criteria, enabled_platforms)
    
    def set_searching(self, searching: bool):
        """Set searching state"""
        self.search_btn.setEnabled(not searching)
        if searching:
            self.search_btn.setText("🔄 Searching...")
        else:
            self.search_btn.setText("🔍 Search All Platforms")


class PlatformResultsWidget(QWidget):
    """Widget showing search results for a single platform"""
    
    selection_changed = pyqtSignal()
    
    def __init__(self, platform_name: str, parent=None):
        super().__init__(parent)
        self.platform_name = platform_name
        self.videos = []
        self.video_items = {}
        self.thumbnail_loader = None
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        
        # Platform header
        header_layout = QHBoxLayout()
        
        platform_icons = {
            'youtube': '📺',
            'twitch': '🎮', 
            'tiktok': '🎵'
        }
        
        icon = platform_icons.get(self.platform_name, '📹')
        title = QLabel(f"{icon} {self.platform_name.upper()}")
        title.setProperty("class", "platform-title")
        
        self.count_label = QLabel("0 videos")
        self.count_label.setProperty("class", "count-label")
        
        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(self.count_label)
        
        layout.addLayout(header_layout)
        
        # Selection controls
        controls_layout = QHBoxLayout()
        
        self.select_all_btn = QPushButton("Select All")
        self.select_all_btn.setMaximumWidth(80)
        self.select_all_btn.clicked.connect(self.select_all)
        
        self.select_none_btn = QPushButton("None")
        self.select_none_btn.setMaximumWidth(60)
        self.select_none_btn.clicked.connect(self.select_none)
        
        self.selected_count_label = QLabel("0 selected")
        self.selected_count_label.setProperty("class", "selected-count")
        
        controls_layout.addWidget(self.select_all_btn)
        controls_layout.addWidget(self.select_none_btn)
        controls_layout.addStretch()
        controls_layout.addWidget(self.selected_count_label)
        
        layout.addLayout(controls_layout)
        
        # Results scroll area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout()
        self.results_layout.setSpacing(8)
        self.results_container.setLayout(self.results_layout)
        
        scroll_area.setWidget(self.results_container)
        layout.addWidget(scroll_area, 1)
        
        # Status label
        self.status_label = QLabel("Ready to search")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setProperty("class", "status")
        layout.addWidget(self.status_label)
        
        self.setLayout(layout)
        
        # Initialize thumbnail loader
        self.thumbnail_loader = ThumbnailLoader()
        self.thumbnail_loader.thumbnail_loaded.connect(self.on_thumbnail_loaded)
        self.thumbnail_loader.start()
    
    def set_videos(self, videos: List[VideoInfo]):
        """Set videos for this platform"""
        self.clear_videos()
        self.videos = videos
        
        self.count_label.setText(f"{len(videos)} videos")
        self.status_label.setText("") if videos else self.status_label.setText("No results found")
        
        # Create video items
        for video in videos:
            video_item = CompactVideoItem(video)
            video_item.selection_changed.connect(self.on_selection_changed)
            
            self.results_layout.addWidget(video_item)
            self.video_items[video.id] = video_item
            
            # Queue thumbnail loading
            if video.thumbnail_url:
                self.thumbnail_loader.add_thumbnail(video.id, video.thumbnail_url)
        
        self.results_layout.addStretch()
        self.update_selection_count()
    
    def clear_videos(self):
        """Clear all videos"""
        for i in reversed(range(self.results_layout.count())):
            child = self.results_layout.itemAt(i).widget()
            if child:
                child.deleteLater()
        
        self.video_items.clear()
        self.videos.clear()
        self.count_label.setText("0 videos")
        self.update_selection_count()
    
    def on_thumbnail_loaded(self, video_id: str, pixmap: QPixmap):
        """Handle thumbnail loaded"""
        if video_id in self.video_items:
            self.video_items[video_id].set_thumbnail(pixmap)
    
    def on_selection_changed(self):
        """Handle selection change"""
        self.update_selection_count()
        self.selection_changed.emit()
    
    def select_all(self):
        """Select all videos"""
        for item in self.video_items.values():
            item.set_selected(True)
    
    def select_none(self):
        """Deselect all videos"""
        for item in self.video_items.values():
            item.set_selected(False)
    
    def update_selection_count(self):
        """Update selection count label"""
        selected = sum(1 for item in self.video_items.values() if item.is_selected())
        self.selected_count_label.setText(f"{selected} selected")
    
    def get_selected_videos(self) -> List[VideoInfo]:
        """Get selected videos"""
        return [item.video_info for item in self.video_items.values() if item.is_selected()]
    
    def set_status(self, status: str):
        """Set status message"""
        self.status_label.setText(status)
    
    def cleanup(self):
        """Clean up resources"""
        if self.thumbnail_loader:
            self.thumbnail_loader.stop()


class CompactVideoItem(QWidget):
    """Compact video item for platform results"""
    
    selection_changed = pyqtSignal()
    
    def __init__(self, video_info: VideoInfo, parent=None):
        super().__init__(parent)
        self.video_info = video_info
        self.init_ui()
    
    def init_ui(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)
        
        # Checkbox
        self.checkbox = QCheckBox()
        self.checkbox.stateChanged.connect(self.selection_changed.emit)
        layout.addWidget(self.checkbox)
        
        # Thumbnail (smaller)
        self.thumbnail_label = QLabel()
        self.thumbnail_label.setFixedSize(80, 60)
        self.thumbnail_label.setStyleSheet("border: 1px solid #ddd; background: #f5f5f5;")
        self.thumbnail_label.setAlignment(Qt.AlignCenter)
        self.thumbnail_label.setText("📹")
        self.thumbnail_label.setScaledContents(True)
        layout.addWidget(self.thumbnail_label)
        
        # Info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        # Title (truncated)
        title_text = self.video_info.title[:45] + "..." if len(self.video_info.title) > 45 else self.video_info.title
        title_label = QLabel(title_text)
        title_label.setWordWrap(False)
        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(9)
        title_label.setFont(title_font)
        info_layout.addWidget(title_label)
        
        # Metadata
        meta_parts = []
        if self.video_info.duration:
            meta_parts.append(f"⏱️{self.video_info.duration}s")
        if self.video_info.view_count:
            views = self.format_number(self.video_info.view_count)
            meta_parts.append(f"👁️{views}")
        
        meta_text = " | ".join(meta_parts)
        meta_label = QLabel(meta_text)
        meta_label.setProperty("class", "meta")
        info_layout.addWidget(meta_label)
        
        # Uploader
        if self.video_info.uploader:
            uploader_text = self.video_info.uploader[:20] + "..." if len(self.video_info.uploader) > 20 else self.video_info.uploader
            uploader_label = QLabel(f"👤 {uploader_text}")
            uploader_label.setProperty("class", "uploader")
            info_layout.addWidget(uploader_label)
        
        info_widget = QWidget()
        info_widget.setLayout(info_layout)
        layout.addWidget(info_widget, 1)
        
        self.setLayout(layout)
        
        # Styling
        self.setStyleSheet("""
            CompactVideoItem {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                background: white;
                margin: 2px;
            }
            CompactVideoItem:hover {
                border-color: #0A84FF;
                background: #F5F5F7;
            }
            QLabel[class="meta"] {
                color: #666;
                font-size: 10px;
            }
            QLabel[class="uploader"] {
                color: #888;
                font-size: 9px;
            }
        """)
    
    def set_thumbnail(self, pixmap: QPixmap):
        """Set thumbnail"""
        scaled = pixmap.scaled(80, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.thumbnail_label.setPixmap(scaled)
        self.thumbnail_label.setText("")
    
    def is_selected(self) -> bool:
        """Check if selected"""
        return self.checkbox.isChecked()
    
    def set_selected(self, selected: bool):
        """Set selection state"""
        self.checkbox.setChecked(selected)
    
    def format_number(self, num: int) -> str:
        """Format number for display"""
        if num < 1000:
            return str(num)
        elif num < 1000000:
            return f"{num/1000:.1f}K"
        else:
            return f"{num/1000000:.1f}M"


class MultiPlatformSearchUI(QMainWindow):
    """Main UI for multi-platform search and download"""
    
    def __init__(self):
        super().__init__()
        self.search_thread = None
        self.download_thread = None
        self.platform_widgets = {}
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle("Multi-Platform Video Search & Download")
        self.setGeometry(100, 100, 1600, 900)
        self.setStyleSheet(get_apple_hig_stylesheet())
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(15)
        
        # Left column - Search criteria (25% width)
        self.search_widget = SearchCriteriaWidget()
        self.search_widget.setMaximumWidth(400)
        self.search_widget.setMinimumWidth(350)
        self.search_widget.search_requested.connect(self.on_search_requested)
        
        # Middle columns - Platform results (75% width)
        results_splitter = QSplitter(Qt.Horizontal)
        
        # YouTube results
        self.youtube_widget = PlatformResultsWidget("youtube")
        self.youtube_widget.selection_changed.connect(self.update_download_button)
        
        # Twitch results  
        self.twitch_widget = PlatformResultsWidget("twitch")
        self.twitch_widget.selection_changed.connect(self.update_download_button)
        
        # TikTok results
        self.tiktok_widget = PlatformResultsWidget("tiktok") 
        self.tiktok_widget.selection_changed.connect(self.update_download_button)
        
        results_splitter.addWidget(self.youtube_widget)
        results_splitter.addWidget(self.twitch_widget)
        results_splitter.addWidget(self.tiktok_widget)
        results_splitter.setStretchFactor(0, 1)
        results_splitter.setStretchFactor(1, 1)
        results_splitter.setStretchFactor(2, 1)
        
        self.platform_widgets = {
            'youtube': self.youtube_widget,
            'twitch': self.twitch_widget,
            'tiktok': self.tiktok_widget
        }
        
        main_layout.addWidget(self.search_widget)
        main_layout.addWidget(results_splitter, 3)  # Give results more space
        
        central_widget.setLayout(main_layout)
        
        # Status bar with download controls
        self.statusBar().showMessage("Ready to search videos across platforms")
        
        # Download controls in status bar
        status_widget = QWidget()
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(5, 5, 5, 5)
        
        self.download_btn = QPushButton("📥 Download Selected")
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self.download_selected)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumWidth(200)
        
        self.selected_count_label = QLabel("0 videos selected")
        
        status_layout.addWidget(self.selected_count_label)
        status_layout.addStretch()
        status_layout.addWidget(self.progress_bar)
        status_layout.addWidget(self.download_btn)
        
        status_widget.setLayout(status_layout)
        self.statusBar().addPermanentWidget(status_widget)
    
    def get_stylesheet(self):
        """Get the modern stylesheet"""
        return """
            QMainWindow {
                background-color: #F5F5F7;
                font-family: 'DM Sans', 'Segoe UI', sans-serif;
            }
            
            QLabel[class="section-title"] {
                font-size: 18px;
                font-weight: bold;
                color: #0f172a;
                margin: 10px 0;
                padding: 10px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0A84FF, stop:1 #0A84FF);
                border-radius: 8px;
                color: white;
            }
            
            QLabel[class="platform-title"] {
                font-size: 16px;
                font-weight: bold;
                color: #1D1D1F;
            }
            
            QLabel[class="count-label"] {
                color: #8E8E93;
                font-size: 12px;
            }
            
            QLabel[class="selected-count"] {
                color: #0A84FF;
                font-weight: bold;
                font-size: 11px;
            }
            
            QLabel[class="status"] {
                color: #8E8E93;
                font-style: italic;
                font-size: 11px;
            }
            
            QPushButton {
                background-color: #0A84FF;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 12px;
                font-weight: 500;
            }
            
            QPushButton:hover {
                background-color: #0A84FF;
            }
            
            QPushButton:disabled {
                background-color: #94a3b8;
                color: #cbd5e1;
            }
            
            QLineEdit, QSpinBox {
                background-color: white;
                border: 2px solid #e2e8f0;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 12px;
            }
            
            QComboBox {
                background-color: #ffffff;
                border: 2px solid #e2e8f0;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 12px;
                color: #1D1D1F;
                min-height: 16px;
            }
            
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 25px;
                border: none;
                border-top-right-radius: 6px;
                border-bottom-right-radius: 6px;
                background-color: #F5F5F7;
            }
            
            QComboBox::down-arrow {
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTQiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDE0IDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDFMNyA3TDEzIDEiIHN0cm9rZT0iIzY0NzQ4YiIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPHN2Zz4K);
                width: 12px;
                height: 7px;
            }
            
            QComboBox:hover {
                border-color: #cbd5e1;
            }
            
            QComboBox:hover::drop-down {
                background-color: #f1f5f9;
            }
            
            QComboBox:hover::down-arrow {
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTQiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDE0IDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDFMNyA3TDEzIDEiIHN0cm9rZT0iIzM3NDE1MSIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPHN2Zz4K);
            }
            
            QComboBox:focus {
                border-color: #0A84FF;
                outline: none;
            }
            
            QComboBox:focus::drop-down {
                background-color: #eff6ff;
            }
            
            QComboBox:focus::down-arrow {
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTQiIGhlaWdodD0iOCIgdmlld0JveD0iMCAwIDE0IDgiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDFMNyA3TDEzIDEiIHN0cm9rZT0iIzNiODJmNiIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPHN2Zz4K);
            }
            
            QComboBox QAbstractItemView {
                background-color: #ffffff;
                border: 2px solid #e2e8f0;
                border-radius: 6px;
                selection-background-color: #0A84FF;
                selection-color: #ffffff;
                padding: 4px;
                outline: none;
            }
            
            QComboBox QAbstractItemView::item {
                height: 32px;
                padding: 6px 10px;
                border: none;
                border-radius: 4px;
                margin: 1px;
            }
            
            QComboBox QAbstractItemView::item:hover {
                background-color: #f1f5f9;
                color: #1D1D1F;
            }
            
            QComboBox QAbstractItemView::item:selected {
                background-color: #0A84FF;
                color: #ffffff;
            }
            
            QLineEdit:focus, QSpinBox:focus {
                border-color: #0A84FF;
            }
            
            QGroupBox {
                font-weight: bold;
                border: 2px solid #e2e8f0;
                border-radius: 8px;
                margin-top: 8px;
                padding-top: 12px;
                background-color: white;
            }
            
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 6px;
                color: #374151;
                font-size: 12px;
                background-color: white;
            }
            
            QTextEdit[class="info"] {
                background-color: #eff6ff;
                border: 1px solid #93c5fd;
                border-radius: 4px;
                padding: 8px;
                font-size: 10px;
            }
            
            QCheckBox {
                spacing: 6px;
            }
            
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 3px;
                border: 2px solid #cbd5e1;
                background-color: white;
            }
            
            QCheckBox::indicator:checked {
                background-color: #0A84FF;
                border-color: #0A84FF;
            }
            
            QProgressBar {
                background-color: #f1f5f9;
                border: 1px solid #e2e8f0;
                border-radius: 4px;
                text-align: center;
                font-size: 10px;
            }
            
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0A84FF, stop:1 #0A84FF);
                border-radius: 3px;
            }
            
            QSplitter::handle {
                background-color: #cbd5e1;
                width: 2px;
            }
            
            QScrollArea {
                border: none;
                background: transparent;
            }
        """
    
    def on_search_requested(self, criteria: SearchCriteria, platforms: List[str]):
        """Handle search request"""
        if self.search_thread and self.search_thread.isRunning():
            return
        
        # Clear previous results
        for widget in self.platform_widgets.values():
            widget.clear_videos()
        
        # Update UI state
        self.search_widget.set_searching(True)
        
        # Set status for enabled platforms
        for platform in platforms:
            if platform in self.platform_widgets:
                self.platform_widgets[platform].set_status("🔄 Searching...")
        
        # Start search
        self.search_thread = MultiPlatformSearchThread(criteria, platforms)
        self.search_thread.platform_results.connect(self.on_platform_results)
        self.search_thread.progress_update.connect(self.on_search_progress)
        self.search_thread.error_occurred.connect(self.on_search_error)
        self.search_thread.search_complete.connect(self.on_search_complete)
        self.search_thread.start()
    
    def on_platform_results(self, platform: str, videos: List[VideoInfo]):
        """Handle results from a platform"""
        if platform in self.platform_widgets:
            self.platform_widgets[platform].set_videos(videos)
    
    def on_search_progress(self, platform: str, message: str):
        """Handle search progress update"""
        if platform in self.platform_widgets:
            self.platform_widgets[platform].set_status(message)
    
    def on_search_error(self, platform: str, error: str):
        """Handle search error"""
        if platform in self.platform_widgets:
            self.platform_widgets[platform].set_status(f"❌ Error: {error}")
    
    def on_search_complete(self):
        """Handle search completion"""
        self.search_widget.set_searching(False)
        self.update_download_button()
        
        # Update status bar
        total_results = sum(len(widget.videos) for widget in self.platform_widgets.values())
        self.statusBar().showMessage(f"Search complete! Found {total_results} videos across all platforms")
    
    def update_download_button(self):
        """Update download button state"""
        total_selected = 0
        for widget in self.platform_widgets.values():
            total_selected += len(widget.get_selected_videos())
        
        self.download_btn.setEnabled(total_selected > 0)
        self.selected_count_label.setText(f"{total_selected} videos selected")
    
    def download_selected(self):
        """Download all selected videos"""
        # Get all selected videos from all platforms
        all_selected = []
        for widget in self.platform_widgets.values():
            all_selected.extend(widget.get_selected_videos())
        
        if not all_selected:
            QMessageBox.information(self, "No Selection", "No videos selected for download.")
            return
        
        # Choose download directory
        download_dir = QFileDialog.getExistingDirectory(
            self, 
            "Select Download Directory",
            os.path.expanduser("~/Downloads")
        )
        
        if not download_dir:
            return
        
        # Show download progress
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(all_selected))
        self.download_btn.setEnabled(False)
        
        # Start download (simplified - you'd want to use a proper download thread)
        QMessageBox.information(
            self, 
            "Download Started", 
            f"Starting download of {len(all_selected)} videos to:\n{download_dir}\n\n"
            f"This is a demo - actual download implementation would go here."
        )
        
        # Reset UI
        self.progress_bar.setVisible(False)
        self.download_btn.setEnabled(True)
    
    def closeEvent(self, event):
        """Handle close event"""
        # Stop any running operations
        if self.search_thread and self.search_thread.isRunning():
            self.search_thread.stop()
            self.search_thread.quit()
            self.search_thread.wait()
        
        # Clean up platform widgets
        for widget in self.platform_widgets.values():
            widget.cleanup()
        
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Multi-Platform Video Search")
    
    window = MultiPlatformSearchUI()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()