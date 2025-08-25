import sys
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                           QWidget, QPushButton, QTextEdit, QLabel, QProgressBar, 
                           QSplitter, QTabWidget, QMessageBox, QFileDialog, QLineEdit,
                           QStackedWidget, QGroupBox, QFormLayout, QScrollArea)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QTextCursor

# Import our custom components and Apple HIG stylesheet
from apple_hig_stylesheet import get_apple_hig_stylesheet
from ui_components.platform_selector import PlatformSelector
from ui_components.video_selection_widget import VideoSelectionWidget
from enhanced_video_processor import EnhancedVideoProcessor, VideoDownloadQueue
from platform_extractors import VideoInfo

import tempfile
import threading
from typing import List, Dict, Any


class VideoFetchThread(QThread):
    """Thread for fetching videos from platform sources"""
    
    videos_fetched = pyqtSignal(list)  # List of VideoInfo objects
    progress_update = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, platform: str, source_url: str, options: Dict[str, Any]):
        super().__init__()
        self.platform = platform
        self.source_url = source_url
        self.options = options
        self.processor = EnhancedVideoProcessor()
        self.should_stop = False
    
    def run(self):
        """Fetch videos from the source"""
        try:
            # Use safe text without emojis to avoid Unicode crashes
            self.progress_update.emit(f"Connecting to {self.platform.upper()}...")
            
            # Get videos from source
            # Extract max_videos to avoid parameter conflict
            max_videos = self.options.get('max_videos', 50)
            options_copy = self.options.copy()
            options_copy.pop('max_videos', None)  # Remove to avoid conflict
            
            videos = self.processor.get_videos_from_source(
                self.source_url, 
                max_videos=max_videos,
                **options_copy
            )
            
            if self.should_stop:
                return
            
            if videos:
                self.progress_update.emit(f"SUCCESS: Found {len(videos)} videos from {self.platform}")
                self.videos_fetched.emit(videos)
            else:
                self.error_occurred.emit(f"No videos found from the provided {self.platform} source.\n\n"
                                       f"This could be due to:\n"
                                       f"- Invalid or inaccessible URL\n"
                                       f"- Platform restrictions or rate limiting\n"
                                       f"- Network connectivity issues\n\n"
                                       f"Try a different URL or check your connection.")
                
        except UnicodeEncodeError as e:
            # Handle Unicode encoding errors specifically
            if not self.should_stop:
                self.error_occurred.emit(f"Text encoding error during {self.platform} fetch. Please try again.")
        except Exception as e:
            if not self.should_stop:
                # Clean the error message to avoid Unicode issues
                error_msg = str(e).encode('ascii', 'ignore').decode('ascii')
                self.error_occurred.emit(f"Error fetching videos from {self.platform}: {error_msg}")
        finally:
            try:
                self.processor.cleanup()
            except:
                pass  # Ignore cleanup errors
    
    def stop(self):
        """Stop the fetch operation"""
        self.should_stop = True


class VideoDownloadThread(QThread):
    """Thread for downloading selected videos"""
    
    progress_update = pyqtSignal(str)
    progress_changed = pyqtSignal(int)  # Percentage complete
    download_complete = pyqtSignal(list)  # List of download results
    error_occurred = pyqtSignal(str)
    
    def __init__(self, videos: List[VideoInfo], output_dir: str):
        super().__init__()
        self.videos = videos
        self.output_dir = output_dir
        self.processor = EnhancedVideoProcessor()
        self.should_stop = False
    
    def run(self):
        """Download all selected videos"""
        try:
            os.makedirs(self.output_dir, exist_ok=True)
            
            def progress_callback(current, total, message):
                if self.should_stop:
                    return
                try:
                    percentage = int((current / total) * 100)
                    self.progress_changed.emit(percentage)
                    # Clean message to avoid Unicode issues
                    clean_message = message.encode('ascii', 'ignore').decode('ascii') if message else "Processing..."
                    self.progress_update.emit(clean_message)
                except:
                    pass  # Ignore callback errors
            
            self.progress_update.emit(f"Starting download of {len(self.videos)} videos...")
            
            # Download videos using batch download
            results = self.processor.batch_download(
                self.videos, 
                self.output_dir, 
                progress_callback
            )
            
            if not self.should_stop:
                self.download_complete.emit(results)
                
        except UnicodeEncodeError as e:
            # Handle Unicode encoding errors specifically
            if not self.should_stop:
                self.error_occurred.emit("Text encoding error during download. Please try again.")
        except Exception as e:
            if not self.should_stop:
                # Clean error message to avoid Unicode issues
                error_msg = str(e).encode('ascii', 'ignore').decode('ascii')
                self.error_occurred.emit(f"Error during download: {error_msg}")
        finally:
            try:
                self.processor.cleanup()
            except:
                pass  # Ignore cleanup errors
    
    def stop(self):
        """Stop the download operation"""
        self.should_stop = True


class EnhancedClipperUI(QMainWindow):
    """Enhanced multi-platform video downloader UI"""
    
    def __init__(self):
        super().__init__()
        self.fetch_thread = None
        self.download_thread = None
        self.current_videos = []
        self.output_directory = None
        self.init_ui()
        self.setup_connections()
    
    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle("Multi-Platform Video Downloader")
        self.setGeometry(100, 100, 1200, 800)
        self.setStyleSheet(self.get_modern_stylesheet())
        
        # Central widget with splitter
        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Left sidebar for navigation
        sidebar = QWidget()
        sidebar.setFixedWidth(200)
        sidebar.setStyleSheet("""
            QWidget {
                background-color: #F5F5F7;
                border-right: 1px solid #D1D1D6;
            }
        """)
        
        sidebar_layout = QVBoxLayout()
        sidebar_layout.setContentsMargins(20, 20, 20, 20)
        sidebar_layout.setSpacing(10)
        
        # Navigation title
        nav_title = QLabel("Navigation")
        nav_title.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #1D1D1F;
                margin-bottom: 10px;
            }
        """)
        sidebar_layout.addWidget(nav_title)
        
        # Navigation buttons
        nav_button_style = """
            QPushButton {
                background-color: #0A84FF;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 16px;
                font-size: 14px;
                font-weight: 500;
                text-align: left;
                margin-bottom: 5px;
            }
            QPushButton:hover {
                background-color: #0066CC;
            }
            QPushButton:pressed {
                background-color: #004499;
            }
            QPushButton[selected="true"] {
                background-color: #004499;
            }
        """
        
        # Downloader link
        self.downloader_btn = QPushButton("📥 Downloader")
        self.downloader_btn.setStyleSheet(nav_button_style)
        self.downloader_btn.clicked.connect(self.show_downloader)
        sidebar_layout.addWidget(self.downloader_btn)
        
        # Editor link
        self.editor_btn = QPushButton("✂️ Editor")
        self.editor_btn.setStyleSheet(nav_button_style)
        self.editor_btn.clicked.connect(self.show_editor)
        sidebar_layout.addWidget(self.editor_btn)
        
        sidebar_layout.addStretch()
        sidebar.setLayout(sidebar_layout)
        
        # Main content area with stacked widget for switching views
        self.content_stack = QStackedWidget()
        
        # Create downloader page
        self.downloader_page = self.create_downloader_page()
        self.content_stack.addWidget(self.downloader_page)
        
        # Create editor page
        self.editor_page = self.create_editor_page()
        self.content_stack.addWidget(self.editor_page)
        
        # Start with downloader page
        self.content_stack.setCurrentWidget(self.downloader_page)
        
        # Add sidebar and content to main layout
        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.content_stack)
        
        central_widget.setLayout(main_layout)
        
        # Set default output directory
        default_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
        self.set_output_directory(default_dir)
    
    def create_downloader_page(self):
        """Create the downloader page with all existing functionality"""
        page = QWidget()
        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(20)
        
        # Create splitter for main content
        splitter = QSplitter(Qt.Horizontal)
        
        # Left panel - Platform selection and configuration
        left_panel = QWidget()
        left_panel.setMaximumWidth(500)
        left_panel.setMinimumWidth(450)
        left_layout = QVBoxLayout()
        left_layout.setContentsMargins(10, 10, 10, 10)
        
        # Platform selector (now contains status text)
        self.platform_selector = PlatformSelector()
        left_layout.addWidget(self.platform_selector)
        
        # Progress bar only
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMinimumHeight(20)
        self.progress_bar.setRange(0, 100)
        left_layout.addWidget(self.progress_bar)
        left_panel.setLayout(left_layout)
        
        # Right panel - Video selection
        right_panel = QWidget()
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(10, 10, 10, 10)
        
        # Video selection widget
        self.video_selection = VideoSelectionWidget()
        right_layout.addWidget(self.video_selection)
        
        right_panel.setLayout(right_layout)
        
        # Add panels to splitter
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 0)  # Left panel fixed size
        splitter.setStretchFactor(1, 1)  # Right panel expandable
        
        content_layout.addWidget(splitter)
        
        # Bottom action bar
        action_layout = QHBoxLayout()
        
        # Output directory selection
        dir_layout = QHBoxLayout()
        dir_label = QLabel("Output Directory:")
        self.dir_path_label = QLabel("Not selected")
        self.dir_path_label.setProperty("class", "path-label")
        self.select_dir_btn = QPushButton("Choose Folder")
        self.select_dir_btn.clicked.connect(self.select_output_directory)
        
        dir_layout.addWidget(dir_label)
        dir_layout.addWidget(self.dir_path_label, 1)
        dir_layout.addWidget(self.select_dir_btn)
        
        # Control buttons
        control_layout = QHBoxLayout()
        
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setProperty("class", "danger")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_current_operation)
        
        self.open_folder_btn = QPushButton("Open Downloads")
        self.open_folder_btn.setProperty("class", "secondary")
        self.open_folder_btn.clicked.connect(self.open_downloads_folder)
        self.open_folder_btn.setVisible(False)
        
        control_layout.addStretch()
        control_layout.addWidget(self.stop_btn)
        control_layout.addWidget(self.open_folder_btn)
        
        action_layout.addLayout(dir_layout)
        action_layout.addLayout(control_layout)
        
        content_layout.addLayout(action_layout)
        page.setLayout(content_layout)
        
        return page
    
    def create_editor_page(self):
        """Create the editor page for text overlay rendering"""
        page = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        
        # Page title with tabs
        title = QLabel("Video Editor")
        title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 20px;")
        layout.addWidget(title)
        
        # Create tab widget for different editor modes
        self.editor_tabs = QTabWidget()
        
        # Step 1: Simple text overlay (existing functionality)
        step1_tab = self.create_step1_tab()
        self.editor_tabs.addTab(step1_tab, "Step 1: Simple Overlay")
        
        # Step 2: CSV batch processing
        step2_tab = self.create_step2_tab()
        self.editor_tabs.addTab(step2_tab, "Step 2: CSV Batch")
        
        layout.addWidget(self.editor_tabs)
        layout.addStretch()
        page.setLayout(layout)
        
        return page
    
    def create_step1_tab(self):
        """Create Step 1 tab: Simple text overlay (original functionality)"""
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(15)
        
        # File selection group
        file_group = QGroupBox("Input Files")
        file_layout = QFormLayout()
        
        # Video file
        self.editor_video_input = QLineEdit()
        self.editor_video_input.setPlaceholderText("Select MP4 video file...")
        video_browse_btn = QPushButton("Browse")
        video_browse_btn.clicked.connect(self.browse_video_file)
        
        video_layout = QHBoxLayout()
        video_layout.addWidget(self.editor_video_input)
        video_layout.addWidget(video_browse_btn)
        file_layout.addRow("Video File:", video_layout)
        
        # CSV file
        self.editor_csv_input = QLineEdit()
        self.editor_csv_input.setPlaceholderText("Select CSV data file...")
        csv_browse_btn = QPushButton("Browse")
        csv_browse_btn.clicked.connect(self.browse_csv_file)
        
        csv_layout = QHBoxLayout()
        csv_layout.addWidget(self.editor_csv_input)
        csv_layout.addWidget(csv_browse_btn)
        file_layout.addRow("CSV File:", csv_layout)
        
        # Template file
        self.editor_template_input = QLineEdit()
        self.editor_template_input.setPlaceholderText("Select JSON template file...")
        template_browse_btn = QPushButton("Browse")
        template_browse_btn.clicked.connect(self.browse_template_file)
        
        template_layout = QHBoxLayout()
        template_layout.addWidget(self.editor_template_input)
        template_layout.addWidget(template_browse_btn)
        file_layout.addRow("Template File:", template_layout)
        
        # Output directory
        self.editor_output_input = QLineEdit()
        self.editor_output_input.setPlaceholderText("Select output directory...")
        output_browse_btn = QPushButton("Browse")
        output_browse_btn.clicked.connect(self.browse_output_dir)
        
        output_layout = QHBoxLayout()
        output_layout.addWidget(self.editor_output_input)
        output_layout.addWidget(output_browse_btn)
        file_layout.addRow("Output Directory:", output_layout)
        
        file_group.setLayout(file_layout)
        layout.addWidget(file_group)
        
        # Render button
        self.render_btn = QPushButton("🎬 Render Video")
        self.render_btn.setMinimumHeight(50)
        self.render_btn.setStyleSheet("""
            QPushButton {
                background-color: #34C759;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #28A745;
            }
            QPushButton:disabled {
                background-color: #94a3b8;
                color: #cbd5e1;
            }
        """)
        self.render_btn.clicked.connect(self.render_video)
        layout.addWidget(self.render_btn)
        
        # Status output with enhanced error handling
        status_group = QGroupBox("Render Status")
        status_layout = QVBoxLayout()
        
        self.editor_status = QTextEdit()
        self.editor_status.setReadOnly(True)
        self.editor_status.setMaximumHeight(200)
        self.editor_status.setText("Ready to render. Select your input files and click 'Render Video'.")
        
        # Error actions layout
        error_actions = QHBoxLayout()
        
        self.copy_error_btn = QPushButton("📋 Copy Error Report")
        self.copy_error_btn.setVisible(False)
        self.copy_error_btn.clicked.connect(self.copy_error_to_clipboard)
        self.copy_error_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF9500;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #E6830D;
            }
        """)
        
        self.clear_status_btn = QPushButton("🗑️ Clear")
        self.clear_status_btn.clicked.connect(self.clear_status_output)
        self.clear_status_btn.setStyleSheet("""
            QPushButton {
                background-color: #8E8E93;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #6D6D70;
            }
        """)
        
        error_actions.addWidget(self.copy_error_btn)
        error_actions.addWidget(self.clear_status_btn)
        error_actions.addStretch()
        
        status_layout.addWidget(self.editor_status)
        status_layout.addLayout(error_actions)
        status_group.setLayout(status_layout)
        layout.addWidget(status_group)
        
        layout.addStretch()
        tab.setLayout(layout)
        return tab
    
    def create_step2_tab(self):
        """Create Step 2 tab: CSV batch processing with video trimming and text overlays"""
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(15)
        
        # Description
        desc_label = QLabel("Batch process videos from CSV with trimming and text overlays")
        desc_label.setStyleSheet("color: #666; font-style: italic; margin-bottom: 10px;")
        layout.addWidget(desc_label)
        
        # File selection group
        file_group = QGroupBox("Input Configuration")
        file_layout = QFormLayout()
        
        # CSV file
        self.step2_csv_input = QLineEdit()
        self.step2_csv_input.setPlaceholderText("Select CSV file with video instructions...")
        csv_browse_btn = QPushButton("Browse")
        csv_browse_btn.clicked.connect(self.browse_step2_csv)
        
        csv_layout = QHBoxLayout()
        csv_layout.addWidget(self.step2_csv_input)
        csv_layout.addWidget(csv_browse_btn)
        file_layout.addRow("CSV File:", csv_layout)
        
        # Template file
        self.step2_template_input = QLineEdit()
        self.step2_template_input.setText("./default_video_template.json")  # Default template
        self.step2_template_input.setPlaceholderText("Select JSON template file...")
        template_browse_btn = QPushButton("Browse")
        template_browse_btn.clicked.connect(self.browse_step2_template)
        
        template_layout = QHBoxLayout()
        template_layout.addWidget(self.step2_template_input)
        template_layout.addWidget(template_browse_btn)
        file_layout.addRow("Template File:", template_layout)
        
        # Input directory
        self.step2_input_dir = QLineEdit()
        self.step2_input_dir.setText("./downloads")  # Default
        self.step2_input_dir.setPlaceholderText("Directory containing video files...")
        input_browse_btn = QPushButton("Browse")
        input_browse_btn.clicked.connect(self.browse_step2_input_dir)
        
        input_layout = QHBoxLayout()
        input_layout.addWidget(self.step2_input_dir)
        input_layout.addWidget(input_browse_btn)
        file_layout.addRow("Input Directory:", input_layout)
        
        # Output directory
        self.step2_output_dir = QLineEdit()
        self.step2_output_dir.setText("./exports")  # Default
        self.step2_output_dir.setPlaceholderText("Directory for processed videos...")
        output_browse_btn = QPushButton("Browse")
        output_browse_btn.clicked.connect(self.browse_step2_output_dir)
        
        output_layout = QHBoxLayout()
        output_layout.addWidget(self.step2_output_dir)
        output_layout.addWidget(output_browse_btn)
        file_layout.addRow("Output Directory:", output_layout)
        
        file_group.setLayout(file_layout)
        layout.addWidget(file_group)
        
        # CSV Format help
        help_group = QGroupBox("CSV Format")
        help_layout = QVBoxLayout()
        
        help_text = QTextEdit()
        help_text.setReadOnly(True)
        help_text.setMaximumHeight(120)
        help_text.setText("""CSV should contain these columns:
• filename: Video file name (e.g., "video1.mp4")
• start_time: Start time in seconds (e.g., 0.0)
• end_time: End time in seconds (e.g., 10.5)
• headline, subheadline: Text variables for template (customizable)

Template uses variable substitution with {{variable_name}}
JSON template controls video scaling, positioning, and text overlays.

Example CSV:
filename,start_time,end_time,headline,subheadline
"video1.mp4",0.0,10.5,"Amazing Discovery!","Follow for More"
"video2.mp4",5.2,15.8,"Pro Tips Inside","Subscribe Now" """)
        help_text.setStyleSheet("background-color: #f8f9fa; font-family: monospace; font-size: 12px;")
        
        help_layout.addWidget(help_text)
        help_group.setLayout(help_layout)
        layout.addWidget(help_group)
        
        # Action buttons
        button_layout = QHBoxLayout()
        
        # Create sample CSV button
        sample_btn = QPushButton("📄 Create Sample CSV")
        sample_btn.setStyleSheet("""
            QPushButton {
                background-color: #007AFF;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #0056CC;
            }
        """)
        sample_btn.clicked.connect(self.create_sample_csv)
        button_layout.addWidget(sample_btn)
        
        button_layout.addStretch()
        
        # Process button
        self.step2_process_btn = QPushButton("🎬 Process Videos")
        self.step2_process_btn.setMinimumHeight(40)
        self.step2_process_btn.setStyleSheet("""
            QPushButton {
                background-color: #34C759;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 16px;
                font-weight: bold;
                padding: 8px 24px;
            }
            QPushButton:hover {
                background-color: #28A745;
            }
            QPushButton:disabled {
                background-color: #94a3b8;
                color: #cbd5e1;
            }
        """)
        self.step2_process_btn.clicked.connect(self.process_step2_videos)
        button_layout.addWidget(self.step2_process_btn)
        
        layout.addLayout(button_layout)
        
        # Status output with enhanced error handling
        status_group = QGroupBox("Processing Status")
        status_layout = QVBoxLayout()
        
        self.step2_status = QTextEdit()
        self.step2_status.setReadOnly(True)
        self.step2_status.setMaximumHeight(200)
        self.step2_status.setText("Ready to process videos. Select your CSV file and click 'Process Videos'.")
        
        # Error actions layout for Step 2
        error_actions2 = QHBoxLayout()
        
        self.copy_error_btn2 = QPushButton("📋 Copy Error Report")
        self.copy_error_btn2.setVisible(False)
        self.copy_error_btn2.clicked.connect(self.copy_step2_error_to_clipboard)
        self.copy_error_btn2.setStyleSheet("""
            QPushButton {
                background-color: #FF9500;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #E6830D;
            }
        """)
        
        self.clear_status_btn2 = QPushButton("🗑️ Clear")
        self.clear_status_btn2.clicked.connect(self.clear_step2_status_output)
        self.clear_status_btn2.setStyleSheet("""
            QPushButton {
                background-color: #8E8E93;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #6D6D70;
            }
        """)
        
        error_actions2.addWidget(self.copy_error_btn2)
        error_actions2.addWidget(self.clear_status_btn2)
        error_actions2.addStretch()
        
        status_layout.addWidget(self.step2_status)
        status_layout.addLayout(error_actions2)
        status_group.setLayout(status_layout)
        layout.addWidget(status_group)
        
        layout.addStretch()
        tab.setLayout(layout)
        return tab

    def setup_connections(self):
        """Setup signal connections"""
        # Platform selector connections
        self.platform_selector.fetch_requested.connect(self.on_fetch_videos)
        
        # Video selection connections
        self.video_selection.download_requested.connect(self.on_download_videos)
    
    def get_modern_stylesheet(self):
        """Get the comprehensive Apple Human Interface Guidelines stylesheet"""
        return get_apple_hig_stylesheet()
    
    
    def on_fetch_videos(self, platform: str, source_url: str, options: Dict[str, Any]):
        """Handle video fetch request"""
        if self.fetch_thread and self.fetch_thread.isRunning():
            return
        
        # Clear previous results
        self.video_selection.clear_videos()
        self.current_videos.clear()
        
        # Update UI state
        self.platform_selector.set_loading(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate
        self.stop_btn.setEnabled(True)
        self.open_folder_btn.setVisible(False)
        
        # Update status
        self.platform_selector.status_text.clear()
        self.platform_selector.append_status(f"Fetching videos from {platform.upper()}...")
        self.platform_selector.append_status(f"Source: {source_url}")
        self.platform_selector.append_status(f"Options: {options}")
        
        # Start fetch thread
        self.fetch_thread = VideoFetchThread(platform, source_url, options)
        self.fetch_thread.videos_fetched.connect(self.on_videos_fetched)
        self.fetch_thread.progress_update.connect(self.update_status)
        self.fetch_thread.error_occurred.connect(self.on_fetch_error)
        self.fetch_thread.finished.connect(self.on_fetch_finished)
        self.fetch_thread.start()
    
    
    
    def on_videos_fetched(self, videos: List[VideoInfo]):
        """Handle successful video fetch"""
        self.current_videos = videos
        self.video_selection.set_videos(videos)
        
        # Update status
        self.platform_selector.append_status(f"\nSUCCESS: Successfully loaded {len(videos)} videos!")
        self.platform_selector.append_status("Select the videos you want to download from the list on the right.")
    
    def on_fetch_error(self, error_message: str):
        """Handle fetch error"""
        # Clean error message to avoid Unicode issues
        clean_error = error_message.encode('ascii', 'ignore').decode('ascii') if error_message else "Unknown error"
        self.platform_selector.append_status(f"\nERROR: {clean_error}")
        
        # Show error dialog
        try:
            QMessageBox.warning(self, "Fetch Error", clean_error)
        except:
            pass  # Ignore dialog errors
    
    def on_fetch_finished(self):
        """Handle fetch thread completion"""
        self.platform_selector.set_loading(False)
        self.progress_bar.setVisible(False)
        self.stop_btn.setEnabled(False)
        self.fetch_thread = None
    
    def on_download_videos(self, selected_videos: List[VideoInfo]):
        """Handle download request"""
        if not selected_videos:
            QMessageBox.information(self, "No Selection", "Please select videos to download.")
            return
        
        if not self.output_directory:
            QMessageBox.warning(self, "No Output Directory", "Please select an output directory first.")
            return
        
        if self.download_thread and self.download_thread.isRunning():
            return
        
        # Update UI state
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.stop_btn.setEnabled(True)
        self.video_selection.set_loading(True, "Downloading...")
        
        # Update status
        self.platform_selector.append_status(f"\nStarting download of {len(selected_videos)} videos...")
        
        # Start download thread
        self.download_thread = VideoDownloadThread(selected_videos, self.output_directory)
        self.download_thread.progress_update.connect(self.update_status)
        self.download_thread.progress_changed.connect(self.progress_bar.setValue)
        self.download_thread.download_complete.connect(self.on_download_complete)
        self.download_thread.error_occurred.connect(self.on_download_error)
        self.download_thread.finished.connect(self.on_download_finished)
        self.download_thread.start()
    
    def on_download_complete(self, results: List[Dict[str, Any]]):
        """Handle download completion"""
        successful_downloads = [r for r in results if r['success']]
        failed_downloads = [r for r in results if not r['success']]
        
        # Update status
        self.platform_selector.append_status(f"\nDownload Complete!")
        self.platform_selector.append_status(f"Successful: {len(successful_downloads)}")
        
        if failed_downloads:
            self.platform_selector.append_status(f"Failed: {len(failed_downloads)}")
            for failed in failed_downloads[:3]:  # Show first 3 failures
                self.platform_selector.append_status(f"   - {failed['video_info'].title[:40]}: {failed['error']}")
        
        self.platform_selector.append_status(f"\nVideos saved to: {self.output_directory}")
        
        # Show success dialog
        if successful_downloads:
            reply = QMessageBox.question(
                self, 
                "Download Complete", 
                f"Successfully downloaded {len(successful_downloads)} videos!\n\nWould you like to open the downloads folder?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.open_downloads_folder()
        
        self.open_folder_btn.setVisible(True)
    
    def on_download_error(self, error_message: str):
        """Handle download error"""
        self.platform_selector.append_status(f"\nDownload Error: {error_message}")
        QMessageBox.critical(self, "Download Error", error_message)
    
    def on_download_finished(self):
        """Handle download thread completion"""
        self.progress_bar.setVisible(False)
        self.stop_btn.setEnabled(False)
        self.video_selection.set_loading(False)
        self.download_thread = None
    
    def update_status(self, message: str):
        """Update status text"""
        try:
            # Clean message to avoid Unicode issues
            clean_message = message.encode('ascii', 'ignore').decode('ascii') if message else ""
            if clean_message:
                self.platform_selector.append_status(clean_message)
                self.platform_selector.status_text.verticalScrollBar().setValue(
                    self.platform_selector.status_text.verticalScrollBar().maximum()
                )
        except Exception as e:
            # Fallback for any UI update errors
            try:
                self.platform_selector.append_status("Status update...")
            except:
                pass  # Ignore all status update errors
    
    def select_output_directory(self):
        """Select output directory for downloads"""
        directory = QFileDialog.getExistingDirectory(
            self, 
            "Select Download Directory",
            self.output_directory or os.path.expanduser("~/Downloads")
        )
        
        if directory:
            self.set_output_directory(directory)
    
    def set_output_directory(self, directory: str):
        """Set the output directory"""
        self.output_directory = directory
        # Truncate long paths for display
        display_path = directory
        if len(display_path) > 50:
            display_path = "..." + display_path[-47:]
        self.dir_path_label.setText(display_path)
        self.dir_path_label.setToolTip(directory)
    
    def open_downloads_folder(self):
        """Open the downloads folder"""
        if self.output_directory and os.path.exists(self.output_directory):
            os.startfile(self.output_directory)
        else:
            QMessageBox.warning(self, "Folder Not Found", "Downloads folder not found or not set.")
    
    def stop_current_operation(self):
        """Stop current fetch or download operation"""
        if self.fetch_thread and self.fetch_thread.isRunning():
            self.fetch_thread.stop()
            self.fetch_thread.quit()
            self.fetch_thread.wait()
            self.update_status("Fetch operation stopped by user")
        
        if self.download_thread and self.download_thread.isRunning():
            self.download_thread.stop()
            self.download_thread.quit()
            self.download_thread.wait()
            self.update_status("Download operation stopped by user")
        
        self.on_fetch_finished()
        self.on_download_finished()
    
    def show_downloader(self):
        """Show the downloader interface"""
        self.content_stack.setCurrentWidget(self.downloader_page)
        self.downloader_btn.setProperty("selected", "true")
        self.editor_btn.setProperty("selected", "false")
        self.statusBar().showMessage("Multi-Platform Video Downloader is active")
    
    def show_editor(self):
        """Show the editor interface"""
        self.content_stack.setCurrentWidget(self.editor_page)
        self.editor_btn.setProperty("selected", "true")
        self.downloader_btn.setProperty("selected", "false")
        self.statusBar().showMessage("Text Overlay Editor is active")
    
    def browse_video_file(self):
        """Browse for video file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Video File", "", "Video Files (*.mp4 *.avi *.mov *.mkv)"
        )
        if file_path:
            self.editor_video_input.setText(file_path)
    
    def browse_csv_file(self):
        """Browse for CSV file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select CSV File", "", "CSV Files (*.csv)"
        )
        if file_path:
            self.editor_csv_input.setText(file_path)
    
    def browse_template_file(self):
        """Browse for template file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Template File", "", "JSON Files (*.json)"
        )
        if file_path:
            self.editor_template_input.setText(file_path)
    
    def browse_output_dir(self):
        """Browse for output directory"""
        dir_path = QFileDialog.getExistingDirectory(
            self, "Select Output Directory"
        )
        if dir_path:
            self.editor_output_input.setText(dir_path)
    
    def render_video(self):
        """Render video with text overlays"""
        import subprocess
        import os
        
        # Validate inputs
        video_path = self.editor_video_input.text().strip()
        csv_path = self.editor_csv_input.text().strip()
        template_path = self.editor_template_input.text().strip()
        output_dir = self.editor_output_input.text().strip()
        
        if not all([video_path, csv_path, template_path, output_dir]):
            QMessageBox.warning(self, "Missing Files", "Please select all required files and output directory.")
            return
        
        if not os.path.exists(video_path):
            QMessageBox.warning(self, "File Not Found", f"Video file not found: {video_path}")
            return
        
        if not os.path.exists(csv_path):
            QMessageBox.warning(self, "File Not Found", f"CSV file not found: {csv_path}")
            return
        
        if not os.path.exists(template_path):
            QMessageBox.warning(self, "File Not Found", f"Template file not found: {template_path}")
            return
        
        # Build command
        script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render_from_spreadsheet.py")
        
        cmd = [
            "python", script_path,
            "--video", video_path,
            "--sheet", csv_path,
            "--template", template_path,
            "--outdir", output_dir,
            "--row", "0"
        ]
        
        self.editor_status.clear()
        self.editor_status.append("Starting render process...")
        self.editor_status.append(f"Command: {' '.join(cmd)}")
        self.render_btn.setEnabled(False)
        
        try:
            # Run the render command
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
            
            if result.returncode == 0:
                self.editor_status.append("\n✅ SUCCESS!")
                self.editor_status.append(result.stdout)
                QMessageBox.information(self, "Render Complete", "Video rendered successfully!")
            else:
                self.editor_status.append("\n❌ ERROR:")
                self.editor_status.append(result.stderr)
                QMessageBox.critical(self, "Render Failed", f"Rendering failed:\n{result.stderr}")
                
        except FileNotFoundError:
            error_msg = "Python not found. Please ensure Python is installed and in your PATH."
            self.editor_status.append(f"\n❌ ERROR: {error_msg}")
            QMessageBox.critical(self, "Python Not Found", error_msg)
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            self.editor_status.append(f"\n❌ ERROR: {error_msg}")
            QMessageBox.critical(self, "Error", error_msg)
        finally:
            self.render_btn.setEnabled(True)
            
            # Check if this was an error and show copy button
            current_text = self.editor_status.toPlainText()
            if "❌ ERROR:" in current_text or "=== VIDEO RENDERING ERROR REPORT ===" in current_text:
                self.copy_error_btn.setVisible(True)
            else:
                self.copy_error_btn.setVisible(False)
    
    def copy_error_to_clipboard(self):
        """Copy error report to clipboard"""
        try:
            clipboard = QApplication.clipboard()
            error_text = self.editor_status.toPlainText()
            clipboard.setText(error_text)
            
            # Show confirmation
            self.copy_error_btn.setText("✅ Copied!")
            QTimer.singleShot(2000, lambda: self.copy_error_btn.setText("📋 Copy Error Report"))
            
        except Exception as e:
            QMessageBox.warning(self, "Copy Failed", f"Failed to copy to clipboard: {e}")
    
    def clear_status_output(self):
        """Clear the status output"""
        self.editor_status.clear()
        self.editor_status.setText("Status cleared. Ready for next operation.")
        self.copy_error_btn.setVisible(False)
    
    # Step 2 methods
    def browse_step2_csv(self):
        """Browse for Step 2 CSV file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select CSV File", "", "CSV Files (*.csv)"
        )
        if file_path:
            self.step2_csv_input.setText(file_path)
    
    def browse_step2_input_dir(self):
        """Browse for Step 2 input directory"""
        dir_path = QFileDialog.getExistingDirectory(
            self, "Select Input Directory"
        )
        if dir_path:
            self.step2_input_dir.setText(dir_path)
    
    def browse_step2_output_dir(self):
        """Browse for Step 2 output directory"""
        dir_path = QFileDialog.getExistingDirectory(
            self, "Select Output Directory"
        )
        if dir_path:
            self.step2_output_dir.setText(dir_path)
    
    def browse_step2_template(self):
        """Browse for Step 2 template file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select JSON Template", "", "JSON Files (*.json)"
        )
        if file_path:
            self.step2_template_input.setText(file_path)
    
    def create_sample_csv(self):
        """Create a sample CSV file for Step 2"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Sample CSV", "sample_video_data.csv", "CSV Files (*.csv)"
        )
        if file_path:
            try:
                import csv
                sample_data = [
                    ['filename', 'start_time', 'end_time', 'headline', 'subheadline'],
                    ['sample_video.mp4', '0.0', '10.5', 'Amazing Discovery!', 'Follow for More'],
                    ['another_video.mp4', '5.2', '15.8', 'Pro Tips Inside', 'Subscribe Now'],
                    ['third_video.mp4', '2.0', '12.0', 'Game Changer', 'Don\'t Miss Out']
                ]
                
                with open(file_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerows(sample_data)
                
                self.step2_status.clear()
                self.step2_status.append(f"✅ Sample CSV created: {file_path}")
                self.step2_status.append("Edit this file with your video filenames, times, and text.")
                
                # Auto-fill the CSV input
                self.step2_csv_input.setText(file_path)
                
                QMessageBox.information(self, "Sample Created", f"Sample CSV file created:\n{file_path}\n\nEdit the file with your video information and process!")
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to create sample CSV:\n{str(e)}")
    
    def process_step2_videos(self):
        """Process videos using Step 2 functionality"""
        import subprocess
        import os
        
        # Validate inputs
        csv_path = self.step2_csv_input.text().strip()
        template_path = self.step2_template_input.text().strip()
        input_dir = self.step2_input_dir.text().strip()
        output_dir = self.step2_output_dir.text().strip()
        
        if not csv_path:
            QMessageBox.warning(self, "Missing CSV", "Please select a CSV file.")
            return
            
        if not template_path:
            QMessageBox.warning(self, "Missing Template", "Please select a JSON template file.")
            return
            
        if not input_dir:
            QMessageBox.warning(self, "Missing Input Directory", "Please select an input directory.")
            return
            
        if not output_dir:
            QMessageBox.warning(self, "Missing Output Directory", "Please select an output directory.")
            return
        
        if not os.path.exists(csv_path):
            QMessageBox.warning(self, "File Not Found", f"CSV file not found: {csv_path}")
            return
            
        if not os.path.exists(template_path):
            QMessageBox.warning(self, "File Not Found", f"Template file not found: {template_path}")
            return
        
        # Check if MoviePy is installed
        try:
            import moviepy
        except ImportError:
            error_msg = ("MoviePy is required for Step 2 functionality.\n\n"
                        "Please install it with:\n"
                        "pip install moviepy\n\n"
                        "Then restart the application.")
            QMessageBox.critical(self, "MoviePy Required", error_msg)
            self.step2_status.clear()
            self.step2_status.append("❌ ERROR: MoviePy not installed")
            self.step2_status.append("Install with: pip install moviepy")
            return
        
        # Build command using enhanced script
        script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video_editor_step2_enhanced.py")
        
        cmd = [
            "python", script_path,
            "--csv", csv_path,
            "--template", template_path,
            "--input", input_dir,
            "--output", output_dir
        ]
        
        self.step2_status.clear()
        self.step2_status.append("🎬 Starting template-based video processing...")
        self.step2_status.append(f"CSV: {os.path.basename(csv_path)}")
        self.step2_status.append(f"Template: {os.path.basename(template_path)}")
        self.step2_status.append(f"Input: {input_dir}")
        self.step2_status.append(f"Output: {output_dir}")
        self.step2_status.append(f"Command: {' '.join(cmd)}")
        self.step2_status.append("-" * 50)
        
        self.step2_process_btn.setEnabled(False)
        
        try:
            # Run the processing command
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
            
            if result.returncode == 0:
                self.step2_status.append("\n✅ SUCCESS!")
                self.step2_status.append(result.stdout)
                
                # Show completion dialog
                reply = QMessageBox.question(
                    self, "Processing Complete", 
                    "Video processing completed successfully!\n\nWould you like to open the output folder?",
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply == QMessageBox.Yes:
                    try:
                        os.startfile(output_dir)
                    except:
                        # Fallback for non-Windows
                        import webbrowser
                        webbrowser.open(f"file://{os.path.abspath(output_dir)}")
            else:
                self.step2_status.append("\n❌ ERROR:")
                self.step2_status.append(result.stderr)
                QMessageBox.critical(self, "Processing Failed", f"Video processing failed:\n{result.stderr}")
                
        except FileNotFoundError:
            error_msg = "Python not found. Please ensure Python is installed and in your PATH."
            self.step2_status.append(f"\n❌ ERROR: {error_msg}")
            QMessageBox.critical(self, "Python Not Found", error_msg)
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            self.step2_status.append(f"\n❌ ERROR: {error_msg}")
            QMessageBox.critical(self, "Error", error_msg)
        finally:
            self.step2_process_btn.setEnabled(True)
            
            # Check if this was an error and show copy button
            current_text = self.step2_status.toPlainText()
            if "❌ ERROR:" in current_text or "=== ENHANCED VIDEO EDITOR ERROR REPORT ===" in current_text:
                self.copy_error_btn2.setVisible(True)
            else:
                self.copy_error_btn2.setVisible(False)
    
    def copy_step2_error_to_clipboard(self):
        """Copy Step 2 error report to clipboard"""
        try:
            clipboard = QApplication.clipboard()
            error_text = self.step2_status.toPlainText()
            clipboard.setText(error_text)
            
            # Show confirmation
            self.copy_error_btn2.setText("✅ Copied!")
            QTimer.singleShot(2000, lambda: self.copy_error_btn2.setText("📋 Copy Error Report"))
            
        except Exception as e:
            QMessageBox.warning(self, "Copy Failed", f"Failed to copy to clipboard: {e}")
    
    def clear_step2_status_output(self):
        """Clear the Step 2 status output"""
        self.step2_status.clear()
        self.step2_status.setText("Status cleared. Ready for next operation.")
        self.copy_error_btn2.setVisible(False)
    
    def closeEvent(self, event):
        """Handle application close"""
        # Stop any running operations
        self.stop_current_operation()
        
        # Clean up video selection widget
        self.video_selection.cleanup()
        
        event.accept()


def main():
    """Main function to run the application"""
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("Multi-Platform Video Downloader")
        app.setApplicationVersion("2.0")
        
        # Set application icon (if available)
        # app.setWindowIcon(QIcon("icon.png"))
        
        # Handle uncaught exceptions to prevent crashes
        def handle_exception(exc_type, exc_value, exc_traceback):
            if issubclass(exc_type, KeyboardInterrupt):
                sys.__excepthook__(exc_type, exc_value, exc_traceback)
                return
            
            print(f"Uncaught exception: {exc_type.__name__}: {exc_value}")
            import traceback
            traceback.print_exception(exc_type, exc_value, exc_traceback)
            
            # Try to show error dialog if possible
            try:
                from PyQt5.QtWidgets import QMessageBox
                error_msg = f"An unexpected error occurred:\n{exc_type.__name__}: {str(exc_value)}"
                QMessageBox.critical(None, "Application Error", error_msg)
            except:
                pass  # If we can't show dialog, just print
        
        sys.excepthook = handle_exception
        
        window = EnhancedClipperUI()
        window.show()
        
        sys.exit(app.exec_())
        
    except Exception as e:
        print(f"Failed to start application: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()