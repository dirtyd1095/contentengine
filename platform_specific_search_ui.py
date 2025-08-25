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
from ui_components.video_selection_widget import ThumbnailLoader
from enhanced_video_processor import EnhancedVideoProcessor

import threading
from typing import List, Dict, Any, Optional
import requests
from io import BytesIO


class PlatformSearchThread(QThread):
    """Thread for searching a single platform"""
    
    results_ready = pyqtSignal(list)  # List of VideoInfo
    progress_update = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, platform: str, criteria: SearchCriteria):
        super().__init__()
        self.platform = platform
        self.criteria = criteria
        self.should_stop = False
        
        # Initialize extractor
        extractors = {
            'youtube': SearchEnhancedYouTubeExtractor,
            'twitch': SearchEnhancedTwitchExtractor,
            'tiktok': SearchEnhancedTikTokExtractor
        }
        
        self.extractor = extractors[platform]() if platform in extractors else None
    
    def run(self):
        """Search the platform"""
        if not self.extractor:
            self.error_occurred.emit("Platform not supported")
            return
            
        try:
            self.progress_update.emit(f"🔍 Searching {self.platform.upper()}...")
            
            if hasattr(self.extractor, 'search_videos'):
                videos = self.extractor.search_videos(self.criteria)
            else:
                videos = []
            
            if not self.should_stop:
                self.results_ready.emit(videos)
                
        except Exception as e:
            if not self.should_stop:
                self.error_occurred.emit(str(e))
    
    def stop(self):
        """Stop the search"""
        self.should_stop = True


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
        title_text = self.video_info.title[:40] + "..." if len(self.video_info.title) > 40 else self.video_info.title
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


class YouTubeSearchWidget(QWidget):
    """YouTube-specific search widget"""
    
    search_requested = pyqtSignal(object)  # SearchCriteria
    selection_changed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.videos = []
        self.video_items = {}
        self.search_thread = None
        self.thumbnail_loader = None
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(12)
        
        # Header
        header = QLabel("📺 YouTube Shorts")
        header.setProperty("class", "platform-title")
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # Search criteria
        criteria_group = QGroupBox("Search Criteria")
        criteria_layout = QVBoxLayout()
        criteria_layout.setSpacing(8)
        
        # Keywords
        self.keywords_input = QLineEdit()
        self.keywords_input.setPlaceholderText("gaming, funny, tutorial...")
        criteria_layout.addWidget(QLabel("Keywords:"))
        criteria_layout.addWidget(self.keywords_input)
        
        # Category
        category_layout = QHBoxLayout()
        self.category_combo = QComboBox()
        self.category_combo.addItems([
            "Any", "Gaming", "Music", "Comedy", "Education", 
            "Tech", "Lifestyle", "Sports", "News"
        ])
        category_layout.addWidget(QLabel("Category:"))
        category_layout.addWidget(self.category_combo)
        criteria_layout.addLayout(category_layout)
        
        # Shorts filter
        self.shorts_only = QCheckBox("Shorts only (≤60s)")
        self.shorts_only.setChecked(True)
        criteria_layout.addWidget(self.shorts_only)
        
        # Min views
        views_layout = QHBoxLayout()
        self.min_views = QSpinBox()
        self.min_views.setRange(0, 10000000)
        self.min_views.setValue(1000)
        self.min_views.setSingleStep(1000)
        views_layout.addWidget(QLabel("Min Views:"))
        views_layout.addWidget(self.min_views)
        criteria_layout.addLayout(views_layout)
        
        # Max results
        results_layout = QHBoxLayout()
        self.max_results = QSpinBox()
        self.max_results.setRange(5, 50)
        self.max_results.setValue(20)
        results_layout.addWidget(QLabel("Max Results:"))
        results_layout.addWidget(self.max_results)
        criteria_layout.addLayout(results_layout)
        
        # Sort by
        sort_layout = QHBoxLayout()
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Relevance", "Views", "Date", "Duration"])
        sort_layout.addWidget(QLabel("Sort:"))
        sort_layout.addWidget(self.sort_combo)
        criteria_layout.addLayout(sort_layout)
        
        criteria_group.setLayout(criteria_layout)
        layout.addWidget(criteria_group)
        
        # Search button
        self.search_btn = QPushButton("🔍 Search YouTube")
        self.search_btn.setMinimumHeight(35)
        self.search_btn.clicked.connect(self.on_search)
        layout.addWidget(self.search_btn)
        
        # Results section
        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout()
        
        # Controls
        controls_layout = QHBoxLayout()
        self.count_label = QLabel("0 videos")
        self.select_all_btn = QPushButton("All")
        self.select_all_btn.setMaximumWidth(40)
        self.select_all_btn.clicked.connect(self.select_all)
        self.select_none_btn = QPushButton("None")
        self.select_none_btn.setMaximumWidth(50)
        self.select_none_btn.clicked.connect(self.select_none)
        self.selected_label = QLabel("0 selected")
        self.selected_label.setProperty("class", "selected-count")
        
        controls_layout.addWidget(self.count_label)
        controls_layout.addStretch()
        controls_layout.addWidget(self.select_all_btn)
        controls_layout.addWidget(self.select_none_btn)
        controls_layout.addWidget(self.selected_label)
        
        results_layout.addLayout(controls_layout)
        
        # Scroll area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout()
        self.results_layout.setSpacing(5)
        self.results_container.setLayout(self.results_layout)
        
        scroll_area.setWidget(self.results_container)
        results_layout.addWidget(scroll_area, 1)
        
        # Status
        self.status_label = QLabel("Ready to search")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setProperty("class", "status")
        results_layout.addWidget(self.status_label)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group, 1)
        
        self.setLayout(layout)
        
        # Initialize thumbnail loader
        self.thumbnail_loader = ThumbnailLoader()
        self.thumbnail_loader.thumbnail_loaded.connect(self.on_thumbnail_loaded)
        self.thumbnail_loader.start()
    
    def on_search(self):
        """Handle search button click"""
        keywords_text = self.keywords_input.text().strip()
        if not keywords_text:
            QMessageBox.warning(self, "No Keywords", "Please enter search keywords.")
            return
        
        # Create search criteria
        keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
        
        criteria = SearchCriteria(
            keywords=keywords,
            category=self.category_combo.currentText() if self.category_combo.currentText() != "Any" else None,
            duration_max=60 if self.shorts_only.isChecked() else None,
            view_count_min=self.min_views.value() if self.min_views.value() > 0 else None,
            max_results=self.max_results.value(),
            sort_by=self.sort_combo.currentText().lower()
        )
        
        # Start search
        self.clear_results()
        self.set_searching(True)
        
        self.search_thread = PlatformSearchThread("youtube", criteria)
        self.search_thread.results_ready.connect(self.on_results_ready)
        self.search_thread.progress_update.connect(self.set_status)
        self.search_thread.error_occurred.connect(self.on_error)
        self.search_thread.finished.connect(lambda: self.set_searching(False))
        self.search_thread.start()
    
    def on_results_ready(self, videos: List[VideoInfo]):
        """Handle search results"""
        self.videos = videos
        self.count_label.setText(f"{len(videos)} videos")
        self.set_status(f"✅ Found {len(videos)} videos")
        
        # Create video items
        for video in videos:
            item = CompactVideoItem(video)
            item.selection_changed.connect(self.on_selection_changed)
            
            self.results_layout.addWidget(item)
            self.video_items[video.id] = item
            
            # Load thumbnail
            if video.thumbnail_url:
                self.thumbnail_loader.add_thumbnail(video.id, video.thumbnail_url)
        
        self.results_layout.addStretch()
        self.update_selection_count()
    
    def on_error(self, error: str):
        """Handle search error"""
        self.set_status(f"❌ Error: {error}")
    
    def set_searching(self, searching: bool):
        """Set searching state"""
        self.search_btn.setEnabled(not searching)
        if searching:
            self.search_btn.setText("🔄 Searching...")
        else:
            self.search_btn.setText("🔍 Search YouTube")
    
    def set_status(self, status: str):
        """Set status message"""
        self.status_label.setText(status)
    
    def clear_results(self):
        """Clear search results"""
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
        """Update selection count"""
        selected = sum(1 for item in self.video_items.values() if item.is_selected())
        self.selected_label.setText(f"{selected} selected")
    
    def get_selected_videos(self) -> List[VideoInfo]:
        """Get selected videos"""
        return [item.video_info for item in self.video_items.values() if item.is_selected()]
    
    def cleanup(self):
        """Clean up resources"""
        if self.search_thread and self.search_thread.isRunning():
            self.search_thread.stop()
            self.search_thread.quit()
            self.search_thread.wait()
        if self.thumbnail_loader:
            self.thumbnail_loader.stop()


class TwitchSearchWidget(QWidget):
    """Twitch-specific search widget"""
    
    search_requested = pyqtSignal(object)
    selection_changed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.videos = []
        self.video_items = {}
        self.search_thread = None
        self.thumbnail_loader = None
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(12)
        
        # Header
        header = QLabel("🎮 Twitch Clips")
        header.setProperty("class", "platform-title")
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # Search criteria
        criteria_group = QGroupBox("Search Criteria")
        criteria_layout = QVBoxLayout()
        criteria_layout.setSpacing(8)
        
        # Game/Category
        self.game_input = QLineEdit()
        self.game_input.setPlaceholderText("Fortnite, League of Legends, Just Chatting...")
        criteria_layout.addWidget(QLabel("Game/Category:"))
        criteria_layout.addWidget(self.game_input)
        
        # Popular streamers
        streamers_layout = QHBoxLayout()
        self.streamer_combo = QComboBox()
        self.streamer_combo.addItems([
            "All", "ninja", "shroud", "summit1g", "pokimane", "xqcow",
            "asmongold", "lirik", "sodapoppin", "timthetatman", "nickmercs"
        ])
        streamers_layout.addWidget(QLabel("Streamer:"))
        streamers_layout.addWidget(self.streamer_combo)
        criteria_layout.addLayout(streamers_layout)
        
        # Time range
        time_layout = QHBoxLayout()
        self.time_combo = QComboBox()
        self.time_combo.addItems(["24 hours", "7 days", "30 days", "All time"])
        self.time_combo.setCurrentText("7 days")
        time_layout.addWidget(QLabel("Time Range:"))
        time_layout.addWidget(self.time_combo)
        criteria_layout.addLayout(time_layout)
        
        # Min views
        views_layout = QHBoxLayout()
        self.min_views = QSpinBox()
        self.min_views.setRange(0, 1000000)
        self.min_views.setValue(500)
        self.min_views.setSingleStep(100)
        views_layout.addWidget(QLabel("Min Views:"))
        views_layout.addWidget(self.min_views)
        criteria_layout.addLayout(views_layout)
        
        # Max results
        results_layout = QHBoxLayout()
        self.max_results = QSpinBox()
        self.max_results.setRange(5, 50)
        self.max_results.setValue(15)
        results_layout.addWidget(QLabel("Max Results:"))
        results_layout.addWidget(self.max_results)
        criteria_layout.addLayout(results_layout)
        
        criteria_group.setLayout(criteria_layout)
        layout.addWidget(criteria_group)
        
        # Search button
        self.search_btn = QPushButton("🔍 Search Twitch")
        self.search_btn.setMinimumHeight(35)
        self.search_btn.clicked.connect(self.on_search)
        layout.addWidget(self.search_btn)
        
        # Results section (similar to YouTube but simpler)
        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout()
        
        # Controls
        controls_layout = QHBoxLayout()
        self.count_label = QLabel("0 clips")
        self.select_all_btn = QPushButton("All")
        self.select_all_btn.setMaximumWidth(40)
        self.select_all_btn.clicked.connect(self.select_all)
        self.select_none_btn = QPushButton("None")
        self.select_none_btn.setMaximumWidth(50)
        self.select_none_btn.clicked.connect(self.select_none)
        self.selected_label = QLabel("0 selected")
        self.selected_label.setProperty("class", "selected-count")
        
        controls_layout.addWidget(self.count_label)
        controls_layout.addStretch()
        controls_layout.addWidget(self.select_all_btn)
        controls_layout.addWidget(self.select_none_btn)
        controls_layout.addWidget(self.selected_label)
        
        results_layout.addLayout(controls_layout)
        
        # Scroll area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout()
        self.results_layout.setSpacing(5)
        self.results_container.setLayout(self.results_layout)
        
        scroll_area.setWidget(self.results_container)
        results_layout.addWidget(scroll_area, 1)
        
        # Status
        self.status_label = QLabel("Ready to search clips")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setProperty("class", "status")
        results_layout.addWidget(self.status_label)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group, 1)
        
        self.setLayout(layout)
        
        # Initialize thumbnail loader
        self.thumbnail_loader = ThumbnailLoader()
        self.thumbnail_loader.thumbnail_loaded.connect(self.on_thumbnail_loaded)
        self.thumbnail_loader.start()
    
    def on_search(self):
        """Handle search"""
        game_text = self.game_input.text().strip()
        if not game_text:
            game_text = "gaming"  # Default search
        
        # Create criteria
        criteria = SearchCriteria(
            keywords=[game_text],
            view_count_min=self.min_views.value() if self.min_views.value() > 0 else None,
            max_results=self.max_results.value()
        )
        
        # Start search
        self.clear_results()
        self.set_searching(True)
        
        self.search_thread = PlatformSearchThread("twitch", criteria)
        self.search_thread.results_ready.connect(self.on_results_ready)
        self.search_thread.progress_update.connect(self.set_status)
        self.search_thread.error_occurred.connect(self.on_error)
        self.search_thread.finished.connect(lambda: self.set_searching(False))
        self.search_thread.start()
    
    def on_results_ready(self, videos: List[VideoInfo]):
        """Handle results"""
        self.videos = videos
        self.count_label.setText(f"{len(videos)} clips")
        self.set_status(f"✅ Found {len(videos)} clips")
        
        for video in videos:
            item = CompactVideoItem(video)
            item.selection_changed.connect(self.on_selection_changed)
            
            self.results_layout.addWidget(item)
            self.video_items[video.id] = item
            
            if video.thumbnail_url:
                self.thumbnail_loader.add_thumbnail(video.id, video.thumbnail_url)
        
        self.results_layout.addStretch()
        self.update_selection_count()
    
    def on_error(self, error: str):
        """Handle error"""
        self.set_status(f"❌ Error: {error}")
    
    def set_searching(self, searching: bool):
        """Set searching state"""
        self.search_btn.setEnabled(not searching)
        if searching:
            self.search_btn.setText("🔄 Searching...")
        else:
            self.search_btn.setText("🔍 Search Twitch")
    
    def set_status(self, status: str):
        """Set status"""
        self.status_label.setText(status)
    
    def clear_results(self):
        """Clear results"""
        for i in reversed(range(self.results_layout.count())):
            child = self.results_layout.itemAt(i).widget()
            if child:
                child.deleteLater()
        
        self.video_items.clear()
        self.videos.clear()
        self.count_label.setText("0 clips")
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
        """Select all"""
        for item in self.video_items.values():
            item.set_selected(True)
    
    def select_none(self):
        """Select none"""
        for item in self.video_items.values():
            item.set_selected(False)
    
    def update_selection_count(self):
        """Update selection count"""
        selected = sum(1 for item in self.video_items.values() if item.is_selected())
        self.selected_label.setText(f"{selected} selected")
    
    def get_selected_videos(self) -> List[VideoInfo]:
        """Get selected videos"""
        return [item.video_info for item in self.video_items.values() if item.is_selected()]
    
    def cleanup(self):
        """Clean up"""
        if self.search_thread and self.search_thread.isRunning():
            self.search_thread.stop()
            self.search_thread.quit()
            self.search_thread.wait()
        if self.thumbnail_loader:
            self.thumbnail_loader.stop()


class TikTokSearchWidget(QWidget):
    """TikTok-specific search widget"""
    
    search_requested = pyqtSignal(object)
    selection_changed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.videos = []
        self.video_items = {}
        self.search_thread = None
        self.thumbnail_loader = None
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(12)
        
        # Header
        header = QLabel("🎵 TikTok Videos")
        header.setProperty("class", "platform-title")
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # Warning
        warning = QTextEdit()
        warning.setMaximumHeight(60)
        warning.setReadOnly(True)
        warning.setText("⚠️  Limited functionality due to TikTok restrictions.\n"
                       "Uses popular creators instead of hashtag search.")
        warning.setStyleSheet("background: #fef3c7; border: 1px solid #f59e0b;")
        layout.addWidget(warning)
        
        # Search criteria
        criteria_group = QGroupBox("Search Criteria")
        criteria_layout = QVBoxLayout()
        criteria_layout.setSpacing(8)
        
        # Category-based search
        category_layout = QHBoxLayout()
        self.category_combo = QComboBox()
        self.category_combo.addItems([
            "General", "Gaming", "Comedy", "Music", "Dance", "Food", "Fashion"
        ])
        category_layout.addWidget(QLabel("Content Type:"))
        category_layout.addWidget(self.category_combo)
        criteria_layout.addLayout(category_layout)
        
        # Popular creators
        creators_layout = QHBoxLayout()
        self.creator_combo = QComboBox()
        self.creator_combo.addItems([
            "Mix of Popular", "charlidamelio", "addisonre", "bellapoarch", 
            "zachking", "brentrivera", "ninja", "pokimane"
        ])
        creators_layout.addWidget(QLabel("Creator Focus:"))
        creators_layout.addWidget(self.creator_combo)
        criteria_layout.addLayout(creators_layout)
        
        # Max results
        results_layout = QHBoxLayout()
        self.max_results = QSpinBox()
        self.max_results.setRange(5, 25)
        self.max_results.setValue(10)
        results_layout.addWidget(QLabel("Max Results:"))
        results_layout.addWidget(self.max_results)
        criteria_layout.addLayout(results_layout)
        
        criteria_group.setLayout(criteria_layout)
        layout.addWidget(criteria_group)
        
        # Search button
        self.search_btn = QPushButton("🔍 Search TikTok")
        self.search_btn.setMinimumHeight(35)
        self.search_btn.clicked.connect(self.on_search)
        layout.addWidget(self.search_btn)
        
        # Results section (similar structure)
        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout()
        
        # Controls
        controls_layout = QHBoxLayout()
        self.count_label = QLabel("0 videos")
        self.select_all_btn = QPushButton("All")
        self.select_all_btn.setMaximumWidth(40)
        self.select_all_btn.clicked.connect(self.select_all)
        self.select_none_btn = QPushButton("None")
        self.select_none_btn.setMaximumWidth(50)
        self.select_none_btn.clicked.connect(self.select_none)
        self.selected_label = QLabel("0 selected")
        self.selected_label.setProperty("class", "selected-count")
        
        controls_layout.addWidget(self.count_label)
        controls_layout.addStretch()
        controls_layout.addWidget(self.select_all_btn)
        controls_layout.addWidget(self.select_none_btn)
        controls_layout.addWidget(self.selected_label)
        
        results_layout.addLayout(controls_layout)
        
        # Scroll area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout()
        self.results_layout.setSpacing(5)
        self.results_container.setLayout(self.results_layout)
        
        scroll_area.setWidget(self.results_container)
        results_layout.addWidget(scroll_area, 1)
        
        # Status
        self.status_label = QLabel("Ready to search (limited)")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setProperty("class", "status")
        results_layout.addWidget(self.status_label)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group, 1)
        
        self.setLayout(layout)
        
        # Initialize thumbnail loader
        self.thumbnail_loader = ThumbnailLoader()
        self.thumbnail_loader.thumbnail_loaded.connect(self.on_thumbnail_loaded)
        self.thumbnail_loader.start()
    
    def on_search(self):
        """Handle search"""
        category = self.category_combo.currentText().lower()
        
        # Create criteria
        criteria = SearchCriteria(
            keywords=[category] if category != "general" else ["trending"],
            category=category if category != "general" else None,
            max_results=self.max_results.value()
        )
        
        # Start search
        self.clear_results()
        self.set_searching(True)
        
        self.search_thread = PlatformSearchThread("tiktok", criteria)
        self.search_thread.results_ready.connect(self.on_results_ready)
        self.search_thread.progress_update.connect(self.set_status)
        self.search_thread.error_occurred.connect(self.on_error)
        self.search_thread.finished.connect(lambda: self.set_searching(False))
        self.search_thread.start()
    
    def on_results_ready(self, videos: List[VideoInfo]):
        """Handle results"""
        self.videos = videos
        self.count_label.setText(f"{len(videos)} videos")
        self.set_status(f"✅ Found {len(videos)} videos")
        
        for video in videos:
            item = CompactVideoItem(video)
            item.selection_changed.connect(self.on_selection_changed)
            
            self.results_layout.addWidget(item)
            self.video_items[video.id] = item
            
            if video.thumbnail_url:
                self.thumbnail_loader.add_thumbnail(video.id, video.thumbnail_url)
        
        self.results_layout.addStretch()
        self.update_selection_count()
    
    def on_error(self, error: str):
        """Handle error"""
        self.set_status(f"❌ Error: {error}")
    
    def set_searching(self, searching: bool):
        """Set searching state"""
        self.search_btn.setEnabled(not searching)
        if searching:
            self.search_btn.setText("🔄 Searching...")
        else:
            self.search_btn.setText("🔍 Search TikTok")
    
    def set_status(self, status: str):
        """Set status"""
        self.status_label.setText(status)
    
    def clear_results(self):
        """Clear results"""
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
        """Select all"""
        for item in self.video_items.values():
            item.set_selected(True)
    
    def select_none(self):
        """Select none"""
        for item in self.video_items.values():
            item.set_selected(False)
    
    def update_selection_count(self):
        """Update selection count"""
        selected = sum(1 for item in self.video_items.values() if item.is_selected())
        self.selected_label.setText(f"{selected} selected")
    
    def get_selected_videos(self) -> List[VideoInfo]:
        """Get selected videos"""
        return [item.video_info for item in self.video_items.values() if item.is_selected()]
    
    def cleanup(self):
        """Clean up"""
        if self.search_thread and self.search_thread.isRunning():
            self.search_thread.stop()
            self.search_thread.quit()
            self.search_thread.wait()
        if self.thumbnail_loader:
            self.thumbnail_loader.stop()


class PlatformSpecificSearchUI(QMainWindow):
    """Main UI with platform-specific search criteria"""
    
    def __init__(self):
        super().__init__()
        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle("Platform-Specific Video Search & Download")
        self.setGeometry(100, 100, 1600, 1000)
        self.setStyleSheet(get_apple_hig_stylesheet())
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(15)
        
        # Create platform-specific widgets
        self.youtube_widget = YouTubeSearchWidget()
        self.twitch_widget = TwitchSearchWidget()
        self.tiktok_widget = TikTokSearchWidget()
        
        # Connect selection signals
        self.youtube_widget.selection_changed.connect(self.update_download_button)
        self.twitch_widget.selection_changed.connect(self.update_download_button)
        self.tiktok_widget.selection_changed.connect(self.update_download_button)
        
        # Add to layout with equal width
        main_layout.addWidget(self.youtube_widget, 1)
        main_layout.addWidget(self.twitch_widget, 1)
        main_layout.addWidget(self.tiktok_widget, 1)
        
        central_widget.setLayout(main_layout)
        
        # Status bar with download controls
        self.statusBar().showMessage("Ready to search platforms independently")
        
        # Download controls
        status_widget = QWidget()
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(5, 5, 5, 5)
        
        self.selected_count_label = QLabel("0 videos selected")
        
        self.download_btn = QPushButton("📥 Download Selected Videos")
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self.download_selected)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumWidth(200)
        
        status_layout.addWidget(self.selected_count_label)
        status_layout.addStretch()
        status_layout.addWidget(self.progress_bar)
        status_layout.addWidget(self.download_btn)
        
        status_widget.setLayout(status_layout)
        self.statusBar().addPermanentWidget(status_widget)
    
    def get_stylesheet(self):
        """Get modern stylesheet"""
        return """
            QMainWindow {
                background-color: #F5F5F7;
                font-family: 'DM Sans', 'Segoe UI', sans-serif;
            }
            
            QLabel[class="platform-title"] {
                font-size: 20px;
                font-weight: bold;
                color: #1D1D1F;
                padding: 12px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0A84FF, stop:1 #0A84FF);
                border-radius: 8px;
                color: white;
                margin-bottom: 8px;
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
            
            QScrollArea {
                border: none;
                background: transparent;
            }
        """
    
    def update_download_button(self):
        """Update download button state"""
        total_selected = (len(self.youtube_widget.get_selected_videos()) +
                         len(self.twitch_widget.get_selected_videos()) +
                         len(self.tiktok_widget.get_selected_videos()))
        
        self.download_btn.setEnabled(total_selected > 0)
        self.selected_count_label.setText(f"{total_selected} videos selected across platforms")
    
    def download_selected(self):
        """Download all selected videos from all platforms"""
        all_selected = []
        all_selected.extend(self.youtube_widget.get_selected_videos())
        all_selected.extend(self.twitch_widget.get_selected_videos())
        all_selected.extend(self.tiktok_widget.get_selected_videos())
        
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
        
        # Group by platform for display
        platform_counts = {}
        for video in all_selected:
            platform_counts[video.platform] = platform_counts.get(video.platform, 0) + 1
        
        platform_summary = ", ".join([f"{count} {platform}" for platform, count in platform_counts.items()])
        
        # Show download confirmation
        QMessageBox.information(
            self, 
            "Download Started", 
            f"Starting download of {len(all_selected)} videos:\n"
            f"• {platform_summary}\n\n"
            f"Downloads will be saved to:\n{download_dir}\n\n"
            f"(This is a demo - actual download implementation would go here)"
        )
    
    def closeEvent(self, event):
        """Handle close event"""
        self.youtube_widget.cleanup()
        self.twitch_widget.cleanup()
        self.tiktok_widget.cleanup()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Platform-Specific Video Search")
    
    window = PlatformSpecificSearchUI()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()