from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                           QLabel, QPushButton, QCheckBox, QFrame, QGroupBox,
                           QSizePolicy, QSpacerItem, QProgressBar, QTextEdit)
from PyQt5.QtCore import Qt, pyqtSignal, QThread, QTimer, QSize
from PyQt5.QtGui import QPixmap, QFont
from typing import List, Dict, Any, Optional
import requests
from io import BytesIO
from platform_extractors import VideoInfo
from apple_hig_stylesheet import get_apple_hig_stylesheet


class ThumbnailLoader(QThread):
    """Thread for loading video thumbnails asynchronously"""
    
    thumbnail_loaded = pyqtSignal(str, QPixmap)  # video_id, pixmap
    
    def __init__(self):
        super().__init__()
        self.thumbnail_queue = []
        self.running = True
    
    def add_thumbnail(self, video_id: str, thumbnail_url: str):
        """Add thumbnail to loading queue"""
        self.thumbnail_queue.append((video_id, thumbnail_url))
    
    def run(self):
        """Load thumbnails from queue"""
        while self.running and self.thumbnail_queue:
            video_id, thumbnail_url = self.thumbnail_queue.pop(0)
            
            try:
                if thumbnail_url:
                    response = requests.get(thumbnail_url, timeout=10)
                    if response.status_code == 200:
                        pixmap = QPixmap()
                        pixmap.loadFromData(response.content)
                        if not pixmap.isNull():
                            # Scale thumbnail to standard size
                            scaled_pixmap = pixmap.scaled(120, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                            self.thumbnail_loaded.emit(video_id, scaled_pixmap)
            except Exception as e:
                print(f"Error loading thumbnail for {video_id}: {e}")
    
    def stop(self):
        """Stop the thumbnail loader"""
        self.running = False
        self.wait()


class VideoItem(QFrame):
    """Widget representing a single video in the selection list"""
    
    selection_changed = pyqtSignal(str, bool)  # video_id, selected
    
    def __init__(self, video_info: VideoInfo, parent=None):
        super().__init__(parent)
        self.video_info = video_info
        self.selected = False
        self.init_ui()
    
    def init_ui(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Selection checkbox
        self.checkbox = QCheckBox()
        self.checkbox.stateChanged.connect(self.on_selection_changed)
        layout.addWidget(self.checkbox)
        
        
        # Video information
        info_layout = QVBoxLayout()
        info_layout.setSpacing(5)
        
        # Title
        # Clean title to avoid Unicode issues
        clean_title = self.video_info.title.encode('ascii', 'ignore').decode('ascii')
        self.title_label = QLabel(clean_title)
        self.title_label.setWordWrap(True)
        self.title_label.setMaximumHeight(50)
        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(13)
        self.title_label.setFont(title_font)
        info_layout.addWidget(self.title_label)
        
        # Metadata
        metadata_layout = QHBoxLayout()
        metadata_layout.setSpacing(15)
        
        # Duration
        if self.video_info.duration:
            duration_str = self.format_duration(self.video_info.duration)
            duration_label = QLabel(f"Duration: {duration_str}")
            metadata_layout.addWidget(duration_label)
        
        # View count
        if self.video_info.view_count:
            views_str = self.format_views(self.video_info.view_count)
            views_label = QLabel(f"Views: {views_str}")
            metadata_layout.addWidget(views_label)
        
        # Uploader
        if self.video_info.uploader:
            # Clean uploader name to avoid Unicode issues
            clean_uploader = self.video_info.uploader.encode('ascii', 'ignore').decode('ascii')
            uploader_label = QLabel(f"Channel: {clean_uploader}")
            uploader_label.setMaximumWidth(150)
            uploader_label.setProperty("class", "uploader")
            metadata_layout.addWidget(uploader_label)
        
        metadata_layout.addStretch()
        
        metadata_widget = QWidget()
        metadata_widget.setLayout(metadata_layout)
        info_layout.addWidget(metadata_widget)
        
        # Platform badge
        platform_label = QLabel(f"Platform: {self.video_info.platform.upper()}")
        platform_label.setProperty("class", "platform-badge")
        info_layout.addWidget(platform_label)
        
        info_layout.addStretch()
        
        info_widget = QWidget()
        info_widget.setLayout(info_layout)
        layout.addWidget(info_widget, 1)  # Give info section more space
        
        self.setLayout(layout)
        
        # Set styling - Apple HIG Design System
        self.setFrameStyle(QFrame.StyledPanel)
        self.setLineWidth(1)
        self.setStyleSheet(get_apple_hig_stylesheet() + """
            /* VideoItem specific styling */
            VideoItem {
                background-color: #FFFFFF;
                border: 1px solid #D1D1D6;
                border-radius: 12px;
                margin: 8px;
                padding: 4px;
            }
            VideoItem:hover {
                border-color: #007AFF;
                background-color: #F2F2F7;
            }
            QLabel[class="uploader"] {
                color: #8E8E93;
                font-size: 13px;
                font-weight: 400;
            }
            QLabel[class="platform-badge"] {
                background-color: #007AFF;
                color: #FFFFFF;
                padding: 4px 12px;
                border-radius: 8px;
                font-size: 12px;
                font-weight: 600;
                max-width: 100px;
            }
        """)
    
    
    def on_selection_changed(self, state):
        """Handle selection state change"""
        self.selected = state == Qt.Checked
        self.selection_changed.emit(self.video_info.id, self.selected)
        
        # Update visual styling
        if self.selected:
            self.setStyleSheet(self.styleSheet() + """
                VideoItem {
                    border-color: #007AFF;
                    background-color: rgba(0, 122, 255, 0.08);
                    border: 2px solid #007AFF;
                }
            """)
        else:
            # Reset to default styling
            self.init_ui()
    
    def set_selected(self, selected: bool):
        """Programmatically set selection state"""
        self.checkbox.setChecked(selected)
    
    def is_selected(self) -> bool:
        """Check if item is selected"""
        return self.selected
    
    def format_duration(self, seconds: int) -> str:
        """Format duration in seconds to human readable format"""
        if seconds < 60:
            return f"{seconds}s"
        elif seconds < 3600:
            minutes = seconds // 60
            secs = seconds % 60
            return f"{minutes}:{secs:02d}"
        else:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours}:{minutes:02d}:00"
    
    def format_views(self, views: int) -> str:
        """Format view count to human readable format"""
        if views < 1000:
            return str(views)
        elif views < 1000000:
            return f"{views/1000:.1f}K"
        else:
            return f"{views/1000000:.1f}M"


class VideoSelectionWidget(QWidget):
    """Main widget for selecting videos from a list"""
    
    download_requested = pyqtSignal(list)  # List of selected VideoInfo objects
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.video_items: Dict[str, VideoItem] = {}
        self.videos: List[VideoInfo] = []
        self.thumbnail_loader = ThumbnailLoader()
        self.thumbnail_loader.thumbnail_loaded.connect(self.on_thumbnail_loaded)
        self.thumbnail_loader.start()
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Header with controls
        header_layout = QHBoxLayout()
        
        # Selection controls
        selection_layout = QHBoxLayout()
        
        self.select_all_btn = QPushButton("Select All")
        self.select_all_btn.clicked.connect(self.select_all)
        self.select_all_btn.setMinimumWidth(120)
        
        self.select_none_btn = QPushButton("Select None")
        self.select_none_btn.clicked.connect(self.select_none)
        self.select_none_btn.setMinimumWidth(120)
        
        selection_layout.addWidget(self.select_all_btn)
        selection_layout.addWidget(self.select_none_btn)
        selection_layout.addStretch()
        
        # Selection counter
        self.selection_counter = QLabel("0 videos selected")
        self.selection_counter.setProperty("class", "counter")
        
        header_layout.addLayout(selection_layout)
        header_layout.addWidget(self.selection_counter)
        
        layout.addLayout(header_layout)
        
        # Scrollable video list
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.videos_container = QWidget()
        self.videos_layout = QVBoxLayout()
        self.videos_layout.setSpacing(10)
        self.videos_container.setLayout(self.videos_layout)
        
        scroll_area.setWidget(self.videos_container)
        layout.addWidget(scroll_area, 1)  # Give scroll area most space
        
        # Download section
        download_layout = QHBoxLayout()
        
        self.download_btn = QPushButton("Download Selected")
        self.download_btn.setMinimumHeight(50)
        self.download_btn.setMinimumWidth(200)
        self.download_btn.clicked.connect(self.on_download_clicked)
        self.download_btn.setEnabled(False)
        
        download_layout.addStretch()
        download_layout.addWidget(self.download_btn)
        download_layout.addStretch()
        
        layout.addLayout(download_layout)
        
        # Status/loading indicator
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setProperty("class", "status")
        layout.addWidget(self.status_label)
        
        self.setLayout(layout)
    
    def set_videos(self, videos: List[VideoInfo]):
        """Set the list of videos to display"""
        # Clear existing videos
        self.clear_videos()
        
        self.videos = videos
        self.status_label.setText(f"Found {len(videos)} videos")
        
        # Create video items
        for video_info in videos:
            try:
                video_item = VideoItem(video_info)
                video_item.selection_changed.connect(self.on_video_selection_changed)
                
                self.videos_layout.addWidget(video_item)
                self.video_items[video_info.id] = video_item
                
                # Queue thumbnail loading
                if video_info.thumbnail_url:
                    self.thumbnail_loader.add_thumbnail(video_info.id, video_info.thumbnail_url)
            except Exception as e:
                print(f"Error creating video item for {video_info.id}: {e}")
                # Continue with other videos even if one fails
        
        # Add stretch at the end
        self.videos_layout.addStretch()
        
        self.update_selection_counter()
    
    def clear_videos(self):
        """Clear all videos from the list"""
        # Remove all video items
        for i in reversed(range(self.videos_layout.count())):
            child = self.videos_layout.itemAt(i).widget()
            if child:
                child.deleteLater()
        
        self.video_items.clear()
        self.videos.clear()
        self.update_selection_counter()
    
    def on_thumbnail_loaded(self, video_id: str, pixmap: QPixmap):
        """Handle thumbnail loaded signal"""
        if video_id in self.video_items:
            pass  # Thumbnail removed
    
    def on_video_selection_changed(self, video_id: str, selected: bool):
        """Handle individual video selection change"""
        self.update_selection_counter()
        self.update_download_button()
    
    def select_all(self):
        """Select all videos"""
        for video_item in self.video_items.values():
            video_item.set_selected(True)
    
    def select_none(self):
        """Deselect all videos"""
        for video_item in self.video_items.values():
            video_item.set_selected(False)
    
    def update_selection_counter(self):
        """Update the selection counter label"""
        selected_count = sum(1 for item in self.video_items.values() if item.is_selected())
        total_count = len(self.video_items)
        
        self.selection_counter.setText(f"{selected_count} of {total_count} videos selected")
    
    def update_download_button(self):
        """Enable/disable download button based on selection"""
        has_selection = any(item.is_selected() for item in self.video_items.values())
        self.download_btn.setEnabled(has_selection)
    
    def on_download_clicked(self):
        """Handle download button click"""
        selected_videos = []
        
        for video_item in self.video_items.values():
            if video_item.is_selected():
                selected_videos.append(video_item.video_info)
        
        if selected_videos:
            self.download_requested.emit(selected_videos)
    
    def get_selected_videos(self) -> List[VideoInfo]:
        """Get list of selected videos"""
        return [item.video_info for item in self.video_items.values() if item.is_selected()]
    
    def set_loading(self, loading: bool, message: str = ""):
        """Set loading state"""
        if loading:
            self.status_label.setText(f"Loading: {message}")
        else:
            self.status_label.setText("")
    
    def cleanup(self):
        """Clean up resources"""
        self.thumbnail_loader.stop()