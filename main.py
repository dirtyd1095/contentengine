#!/usr/bin/env python3
"""
Main launcher for the Multi-Platform Video Downloader
This is the primary entry point for the application.
"""

import sys
import os
from PyQt5.QtWidgets import QApplication
from enhanced_clipper_ui import EnhancedClipperUI


def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    
    # Set application properties
    app.setApplicationName("Multi-Platform Video Downloader")
    app.setApplicationVersion("2.0")
    app.setOrganizationName("Video Tools")
    
    # Create and show main window
    window = EnhancedClipperUI()
    window.show()
    
    # Start event loop
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()