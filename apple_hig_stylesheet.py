"""
Apple Human Interface Guidelines Design System Stylesheet
Complete implementation of Apple's HIG for PyQt5 applications
"""

def get_apple_hig_stylesheet():
    """Complete Apple Human Interface Guidelines Design System"""
    return """
        /* ===== APPLE HUMAN INTERFACE GUIDELINES DESIGN SYSTEM ===== */
        /* Based on Apple's official HIG specifications */
        
        /* ===== ROOT STYLES & SEMANTIC COLORS ===== */
        * {
            /* SF Pro font family hierarchy */
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Helvetica Neue", system-ui, sans-serif;
        }
        
        #centralWidget {
            /* Apple systemBackground */
            background-color: #FFFFFF;
            color: #1D1D1F; /* Apple labelColor */
        }
        
        /* ===== TYPOGRAPHY SCALE (Apple HIG Text Styles) ===== */
        
        /* Large Title - 34pt, Regular */
        QLabel[class="large-title"] {
            font-size: 34px;
            font-weight: 400;
            color: #1D1D1F; /* labelColor */
        }
        
        /* Title 1 - 28pt, Regular */  
        QLabel[class="title1"], QLabel[class="main-title"] {
            font-size: 28px;
            font-weight: 400;
            color: #1D1D1F;
            margin: 16px 0;
            padding: 24px 32px;
            background-color: #FFFFFF; /* systemBackground */
            border-radius: 16px;
            border: 1px solid #D1D1D6; /* separatorColor */
        }
        
        /* Title 2 - 22pt, Regular */
        QLabel[class="title2"], QLabel[class="title"] {
            font-size: 22px;
            font-weight: 400;
            color: #1D1D1F;
            margin-bottom: 12px;
        }
        
        /* Title 3 - 20pt, Regular */
        QLabel[class="title3"] {
            font-size: 20px;
            font-weight: 400;
            color: #1D1D1F;
        }
        
        /* Headline - 17pt, Semibold */
        QLabel[class="headline"] {
            font-size: 17px;
            font-weight: 600;
            color: #1D1D1F;
        }
        
        /* Body - 17pt, Regular */
        QLabel {
            font-size: 17px;
            font-weight: 400;
            color: #1D1D1F; /* labelColor */
        }
        
        /* Callout - 16pt, Regular */
        QLabel[class="callout"] {
            font-size: 16px;
            font-weight: 400;
            color: #1D1D1F;
        }
        
        /* Subheadline - 15pt, Regular */
        QLabel[class="subheadline"] {
            font-size: 15px;
            font-weight: 400;
            color: #8E8E93; /* secondaryLabelColor */
        }
        
        /* Footnote - 13pt, Regular */
        QLabel[class="footnote"] {
            font-size: 13px;
            font-weight: 400;
            color: #8E8E93; /* secondaryLabelColor */
        }
        
        /* Caption 1 - 12pt, Regular */
        QLabel[class="caption1"] {
            font-size: 12px;
            font-weight: 400;
            color: #8E8E93; /* secondaryLabelColor */
        }
        
        /* Caption 2 - 11pt, Regular */
        QLabel[class="caption2"] {
            font-size: 11px;
            font-weight: 400;
            color: #AEAEB2; /* tertiaryLabelColor */
        }
        
        /* Path labels and info text */
        QLabel[class="path-label"] {
            background-color: #F2F2F7; /* secondarySystemBackground */
            padding: 12px 16px;
            border-radius: 12px;
            border: 1px solid #D1D1D6; /* separatorColor */
            color: #3A3A3C; /* secondaryLabelColor */
            font-size: 15px;
            font-weight: 400;
        }
        
        /* ===== BUTTONS (Apple HIG Button Styles) ===== */
        
        /* Primary Button */
        QPushButton {
            background-color: #007AFF; /* systemBlue */
            color: #FFFFFF;
            border: none;
            border-radius: 8px;
            padding: 12px 24px;
            font-size: 17px;
            font-weight: 600; /* Semibold for buttons */
            min-height: 20px;
            /* Apple-style shadow */
        }
        
        QPushButton:hover {
            background-color: #0051D5; /* systemBlue darker */
        }
        
        QPushButton:pressed {
            background-color: #004BA0; /* systemBlue darkest */
        }
        
        QPushButton:disabled {
            background-color: #AEAEB2; /* tertiaryLabelColor */
            color: #FFFFFF;
        }
        
        /* Secondary Button */
        QPushButton[class="secondary"] {
            background-color: #FFFFFF; /* systemBackground */
            color: #007AFF; /* systemBlue */
            border: 1px solid #D1D1D6; /* separatorColor */
            padding: 12px 24px;
            font-size: 17px;
            font-weight: 600;
        }
        
        QPushButton[class="secondary"]:hover {
            background-color: #F2F2F7; /* secondarySystemBackground */
            border-color: #007AFF; /* systemBlue */
        }
        
        QPushButton[class="secondary"]:pressed {
            background-color: #E5E5EA; /* tertiarySystemBackground */
        }
        
        /* Destructive Button */
        QPushButton[class="danger"] {
            background-color: #FF3B30; /* systemRed */
            color: #FFFFFF;
            padding: 12px 24px;
            font-size: 17px;
            font-weight: 600;
        }
        
        QPushButton[class="danger"]:hover {
            background-color: #D70015; /* systemRed darker */
        }
        
        QPushButton[class="danger"]:pressed {
            background-color: #B20000; /* systemRed darkest */
        }
        
        /* ===== FORM CONTROLS ===== */
        
        /* Text Fields */
        QLineEdit, QSpinBox {
            background-color: #FFFFFF; /* systemBackground */
            border: 1px solid #D1D1D6; /* separatorColor */
            border-radius: 8px;
            padding: 12px 16px;
            font-size: 17px;
            font-weight: 400;
            color: #1D1D1F; /* labelColor */
            min-height: 22px;
            selection-background-color: #007AFF; /* systemBlue */
            selection-color: #FFFFFF;
        }
        
        QLineEdit:focus, QSpinBox:focus {
            border-color: #007AFF; /* systemBlue */
            border-width: 2px;
            background-color: #FFFFFF;
            outline: none;
        }
        
        QLineEdit:hover, QSpinBox:hover {
            border-color: #AEAEB2; /* tertiaryLabelColor */
        }
        
        /* Spinbox arrows */
        QSpinBox::up-button, QSpinBox::down-button {
            subcontrol-origin: border;
            subcontrol-position: top right;
            width: 32px;
            border: none;
            background-color: #F2F2F7; /* secondarySystemBackground */
            border-radius: 4px;
        }
        
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {
            background-color: #E5E5EA; /* tertiarySystemBackground */
        }
        
        QSpinBox::up-button {
            subcontrol-position: top right;
        }
        
        QSpinBox::down-button {
            subcontrol-position: bottom right;
        }
        
        /* Style native spinbox arrows to match text color */
        QSpinBox::up-arrow {
            border: 1px solid #1D1D1F; /* Match labelColor */
            width: 7px;
            height: 7px;
        }
        
        QSpinBox::down-arrow {
            border: 1px solid #1D1D1F; /* Match labelColor */
            width: 7px;
            height: 7px;
        }
        
        QSpinBox:hover::up-arrow,
        QSpinBox:hover::down-arrow {
            border-color: #007AFF; /* systemBlue on hover */
        }
        
        QSpinBox:focus::up-arrow,
        QSpinBox:focus::down-arrow {
            border-color: #007AFF; /* systemBlue on focus */
        }
        
        /* Combo Box */
        QComboBox {
            background-color: #FFFFFF; /* systemBackground */
            border: 1px solid #D1D1D6; /* separatorColor */
            border-radius: 8px;
            padding: 12px 16px;
            font-size: 17px;
            font-weight: 400;
            color: #1D1D1F; /* labelColor */
            min-height: 22px;
            selection-background-color: #007AFF; /* systemBlue */
        }
        
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 32px;
            border: none;
            border-top-right-radius: 8px;
            border-bottom-right-radius: 8px;
            background-color: transparent;
        }
        
        /* Style native combobox arrow to match text color */
        QComboBox::down-arrow {
            border: 1px solid #1D1D1F; /* Match labelColor */
            width: 7px;
            height: 7px;
        }
        
        QComboBox:hover::down-arrow {
            border-color: #007AFF; /* systemBlue on hover */
        }
        
        QComboBox:focus::down-arrow {
            border-color: #007AFF; /* systemBlue on focus */
        }
        
        QComboBox:hover {
            border-color: #AEAEB2; /* tertiaryLabelColor */
            background-color: #FFFFFF;
        }
        
        
        QComboBox:focus {
            border-color: #007AFF; /* systemBlue */
            border-width: 2px;
            outline: none;
            background-color: #FFFFFF;
        }
        
        
        /* Combo Box Dropdown Menu */
        QComboBox QAbstractItemView {
            background-color: #FFFFFF; /* systemBackground */
            border: 1px solid #D1D1D6; /* separatorColor */
            border-radius: 12px;
            selection-background-color: #007AFF; /* systemBlue */
            selection-color: #FFFFFF;
            padding: 8px;
            outline: none;
            /* Apple-style menu shadow */
        }
        
        QComboBox QAbstractItemView::item {
            height: 44px; /* Apple touch target */
            padding: 12px 16px;
            border: none;
            border-radius: 8px;
            margin: 2px;
            font-size: 17px;
            font-weight: 400;
            color: #1D1D1F; /* labelColor */
        }
        
        QComboBox QAbstractItemView::item:hover {
            background-color: #F2F2F7; /* secondarySystemBackground */
            color: #1D1D1F;
        }
        
        QComboBox QAbstractItemView::item:selected {
            background-color: #007AFF; /* systemBlue */
            color: #FFFFFF;
        }
        
        /* ===== CONTAINERS & LAYOUT ===== */
        
        /* Group Box */
        QGroupBox {
            font-size: 17px;
            font-weight: 600;
            color: #1D1D1F; /* labelColor */
            border: 1px solid #D1D1D6; /* separatorColor */
            border-radius: 12px;
            margin-top: 16px; /* 16pt spacing */
            padding-top: 24px; /* 24pt spacing */
            background-color: #FFFFFF; /* systemBackground */
        }
        
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 16px; /* 16pt margin */
            padding: 0 12px 0 12px;
            color: #1D1D1F; /* labelColor */
            font-size: 17px;
            font-weight: 600;
            background-color: #FFFFFF; /* systemBackground */
        }
        
        /* Text Edit */
        QTextEdit {
            background-color: #FFFFFF; /* systemBackground */
            border: 1px solid #D1D1D6; /* separatorColor */
            border-radius: 12px;
            padding: 16px;
            font-size: 17px;
            font-weight: 400;
            color: #1D1D1F; /* labelColor */
            selection-background-color: #007AFF; /* systemBlue */
            selection-color: #FFFFFF;
        }
        
        QTextEdit:focus {
            border-color: #007AFF; /* systemBlue */
            border-width: 2px;
            outline: none;
        }
        
        QTextEdit[class="info"] {
            background-color: rgba(0, 122, 255, 0.1); /* systemBlue with alpha */
            border-color: rgba(0, 122, 255, 0.3);
            color: #1D1D1F; /* labelColor */
        }
        
        QTextEdit[class="warning"] {
            background-color: rgba(255, 204, 0, 0.1); /* systemOrange with alpha */
            border-color: rgba(255, 204, 0, 0.3);
            color: #1D1D1F; /* labelColor */
        }
        
        /* ===== PROGRESS & INDICATORS ===== */
        
        /* Progress Bar */
        QProgressBar {
            background-color: #F2F2F7; /* secondarySystemBackground */
            border: none;
            border-radius: 6px; /* Apple's standard progress bar radius */
            text-align: center;
            font-size: 13px;
            font-weight: 400;
            color: #8E8E93; /* secondaryLabelColor */
            min-height: 8px; /* Apple standard height */
        }
        
        QProgressBar::chunk {
            background-color: #007AFF; /* systemBlue */
            border-radius: 6px;
        }
        
        /* ===== LAYOUT ELEMENTS ===== */
        
        /* Splitter */
        QSplitter::handle {
            background-color: #D1D1D6; /* separatorColor */
            width: 1px;
        }
        
        QSplitter::handle:hover {
            background-color: #007AFF; /* systemBlue */
            width: 2px;
        }
        
        /* Scroll Area */
        QScrollArea {
            border: none;
            background-color: transparent;
        }
        
        /* Scroll Bar */
        QScrollBar:vertical {
            background-color: #F2F2F7; /* secondarySystemBackground */
            width: 12px; /* Apple standard scrollbar width */
            border-radius: 6px;
            margin: 0px;
        }
        
        QScrollBar::handle:vertical {
            background-color: #C7C7CC; /* tertiaryLabelColor */
            border-radius: 6px;
            min-height: 30px;
            margin: 2px;
        }
        
        QScrollBar::handle:vertical:hover {
            background-color: #8E8E93; /* secondaryLabelColor */
        }
        
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            border: none;
            background: none;
        }
        
        /* ===== CHECKBOXES & TOGGLES ===== */
        
        QCheckBox {
            spacing: 12px; /* 12pt Apple spacing */
            color: #1D1D1F; /* labelColor */
            font-size: 17px;
            font-weight: 400;
        }
        
        QCheckBox::indicator {
            width: 20px; /* Apple standard checkbox size */
            height: 20px;
            border-radius: 4px; /* Apple checkbox radius */
            border: 1px solid #D1D1D6; /* separatorColor */
            background-color: #FFFFFF; /* White background when inactive */
        }
        
        QCheckBox::indicator:checked {
            background-color: #007AFF; /* Blue background when active */
            border-color: #007AFF; /* Blue border when active */
            /* White checkmark using simple CSS shapes */
            image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTQiIGhlaWdodD0iMTEiIHZpZXdCb3g9IjAgMCAxNCAxMSIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEuNSA1LjVMNSA5TDEyLjUgMS41IiBzdHJva2U9IiNGRkZGRkYiIHN0cm9rZS13aWR0aD0iMi41IiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPC9zdmc+);
        }
        
        QCheckBox::indicator:hover {
            border-color: #007AFF; /* Blue border on hover */
            background-color: #FFFFFF; /* Keep white background on hover */
        }
        
        QCheckBox::indicator:checked:hover {
            background-color: #0051D5; /* Darker blue when checked and hovered */
            border-color: #0051D5;
        }
    """