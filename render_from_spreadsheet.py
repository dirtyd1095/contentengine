#!/usr/bin/env python3
"""
Lightweight Video Text Overlay Renderer

Prerequisites:
- ffmpeg installed and available on PATH
- Python 3.x with standard library

Usage:
    python render_from_spreadsheet.py --video input.mp4 --sheet data.csv --template template.json --outdir ./output --row 0

CSV Example (save as data.csv):
headline,cta,title
"5 Tips To Fix Squeaky Brakes","Follow for more","Brake Tips"
"How To Change Oil in 3 Steps","Subscribe now","Oil Change"

Template Example (save as template.json):
{
  "video": {"width": 1080, "height": 1920},
  "defaults": {
    "font": "Helvetica", "fontsize": 64, "fontcolor": "white",
    "x": "(w-text_w)/2", "y": "100", "enable_start": 0.0, "enable_end": 6.0,
    "shadowcolor": "black", "shadowx": 2, "shadowy": 2,
    "box": 1, "boxcolor": "black@0.35", "boxborderw": 20
  },
  "layers": [
    {"text_field": "headline", "fontsize": 72, "y": "120", "enable_start": 0.5, "enable_end": 5.5, "align": "center"},
    {"text_field": "cta", "fontsize": 48, "y": "h-220", "enable_start": 4.0, "enable_end": 8.0, "align": "center"}
  ]
}

Output:
- Saves to --outdir with filename: YYYYMMDD_HHMMSS_<title>.mp4
- Fonts: Use "fontfile" for absolute path or "font" for system font name
"""

import argparse
import csv
import json
import subprocess
import sys
import traceback
import platform
import os
from pathlib import Path
from datetime import datetime
import re


def log_error(error_type, error_msg, context=None, command=None, stderr=None, stdout=None):
    """Generate detailed error report for troubleshooting"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    error_report = f"""
=== VIDEO RENDERING ERROR REPORT ===
Timestamp: {timestamp}
Error Type: {error_type}
Error Message: {error_msg}

=== SYSTEM INFORMATION ===
Platform: {platform.platform()}
Python Version: {platform.python_version()}
Current Working Directory: {os.getcwd()}
Script Location: {os.path.abspath(__file__)}

=== COMMAND DETAILS ==="""
    
    if command:
        error_report += f"""
Command Executed: {' '.join(command) if isinstance(command, list) else command}"""
    
    if context:
        error_report += f"""

=== CONTEXT INFORMATION ==="""
        for key, value in context.items():
            error_report += f"""
{key}: {value}"""
    
    if stderr:
        error_report += f"""

=== STDERR OUTPUT ===
{stderr}"""
    
    if stdout:
        error_report += f"""

=== STDOUT OUTPUT ===
{stdout}"""
    
    # Add full traceback if available
    error_report += f"""

=== PYTHON TRACEBACK ===
{traceback.format_exc()}"""
    
    # Check FFmpeg availability
    try:
        ffmpeg_result = subprocess.run(['ffmpeg', '-version'], 
                                     capture_output=True, text=True, timeout=5)
        if ffmpeg_result.returncode == 0:
            ffmpeg_version = ffmpeg_result.stdout.split('\n')[0]
            error_report += f"""

=== FFMPEG STATUS ===
FFmpeg Available: Yes
Version: {ffmpeg_version}"""
        else:
            error_report += f"""

=== FFMPEG STATUS ===
FFmpeg Available: No
Error: {ffmpeg_result.stderr}"""
    except Exception as e:
        error_report += f"""

=== FFMPEG STATUS ===
FFmpeg Available: No
Error checking FFmpeg: {str(e)}"""
    
    error_report += f"""

=== TROUBLESHOOTING STEPS ===
1. Copy this entire error report
2. Check that all file paths exist and are accessible
3. Verify FFmpeg is installed and in PATH
4. Validate CSV and JSON template formats
5. Try with a simpler template or different video file

=== END ERROR REPORT ===
"""
    
    return error_report


def load_csv_row(csv_path, row_index=0):
    """Load a specific row from CSV file as a dictionary."""
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            if row_index >= len(rows):
                error_report = log_error(
                    "CSV_ROW_INDEX_ERROR",
                    f"Row index {row_index} not found in CSV (only {len(rows)} rows)",
                    context={
                        "CSV_Path": csv_path,
                        "Row_Index_Requested": row_index,
                        "Total_Rows_Found": len(rows),
                        "CSV_Columns": list(reader.fieldnames) if hasattr(reader, 'fieldnames') else "Unknown"
                    }
                )
                print(error_report)
                sys.exit(1)
            return rows[row_index]
    except FileNotFoundError:
        error_report = log_error(
            "CSV_FILE_NOT_FOUND",
            f"CSV file not found: {csv_path}",
            context={
                "CSV_Path": csv_path,
                "File_Exists": os.path.exists(csv_path),
                "Parent_Directory": os.path.dirname(csv_path),
                "Parent_Exists": os.path.exists(os.path.dirname(csv_path))
            }
        )
        print(error_report)
        sys.exit(1)
    except Exception as e:
        error_report = log_error(
            "CSV_READING_ERROR",
            f"Error reading CSV: {e}",
            context={
                "CSV_Path": csv_path,
                "Row_Index": row_index,
                "File_Size": os.path.getsize(csv_path) if os.path.exists(csv_path) else "File not found"
            }
        )
        print(error_report)
        sys.exit(1)


def load_template(template_path):
    """Load JSON template file."""
    try:
        with open(template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()
            template = json.loads(template_content)
            return template
    except FileNotFoundError:
        error_report = log_error(
            "TEMPLATE_FILE_NOT_FOUND",
            f"Template file not found: {template_path}",
            context={
                "Template_Path": template_path,
                "File_Exists": os.path.exists(template_path),
                "Parent_Directory": os.path.dirname(template_path),
                "Parent_Exists": os.path.exists(os.path.dirname(template_path))
            }
        )
        print(error_report)
        sys.exit(1)
    except json.JSONDecodeError as e:
        with open(template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()
        error_report = log_error(
            "TEMPLATE_JSON_PARSE_ERROR",
            f"Error parsing template JSON: {e}",
            context={
                "Template_Path": template_path,
                "JSON_Error_Line": getattr(e, 'lineno', 'Unknown'),
                "JSON_Error_Column": getattr(e, 'colno', 'Unknown'),
                "Template_Content_Preview": template_content[:500] + "..." if len(template_content) > 500 else template_content
            }
        )
        print(error_report)
        sys.exit(1)
    except Exception as e:
        error_report = log_error(
            "TEMPLATE_LOADING_ERROR",
            f"Error loading template: {e}",
            context={
                "Template_Path": template_path,
                "File_Size": os.path.getsize(template_path) if os.path.exists(template_path) else "File not found"
            }
        )
        print(error_report)
        sys.exit(1)


def escape_drawtext_text(text):
    """Escape text for ffmpeg drawtext filter."""
    # Escape special characters for drawtext
    text = str(text)
    text = text.replace('\\', '\\\\')  # Backslashes first
    text = text.replace(':', '\\:')    # Colons
    text = text.replace("'", "\\'")    # Single quotes
    text = text.replace('"', '\\"')    # Double quotes
    text = text.replace('%', '\\%')    # Percent signs
    return text


def x_from_align(align):
    """Convert alignment to x expression."""
    align_map = {
        'center': '(w-text_w)/2',
        'left': 'max(40, 40)',
        'right': 'w-text_w-40'
    }
    return align_map.get(align, '(w-text_w)/2')


def build_drawtext_filters(csv_row, template):
    """Build drawtext filter strings for all layers."""
    defaults = template.get('defaults', {})
    layers = template.get('layers', [])
    
    filters = []
    
    for i, layer in enumerate(layers):
        text_field = layer.get('text_field')
        if not text_field:
            print(f"Warning: Layer {i} missing 'text_field', skipping")
            continue
            
        if text_field not in csv_row:
            print(f"Warning: CSV column '{text_field}' not found, skipping layer {i}")
            continue
        
        text_value = csv_row[text_field]
        if not text_value:
            print(f"Warning: Empty text for field '{text_field}', skipping layer {i}")
            continue
        
        # Merge layer settings with defaults
        settings = defaults.copy()
        settings.update(layer)
        
        # Handle alignment
        if 'align' in settings and 'x' not in layer:
            settings['x'] = x_from_align(settings['align'])
        
        # Build drawtext parameters
        escaped_text = escape_drawtext_text(text_value)
        
        params = [f'text={escaped_text}']
        
        # Font settings
        if settings.get('fontfile'):
            params.append(f"fontfile={settings['fontfile']}")
        elif settings.get('font'):
            params.append(f"font={settings['font']}")
        
        # Basic text properties
        for prop in ['fontsize', 'fontcolor', 'x', 'y']:
            if prop in settings:
                params.append(f"{prop}={settings[prop]}")
        
        # Shadow properties
        for prop in ['shadowcolor', 'shadowx', 'shadowy']:
            if prop in settings:
                params.append(f"{prop}={settings[prop]}")
        
        # Box properties
        for prop in ['box', 'boxcolor', 'boxborderw']:
            if prop in settings:
                params.append(f"{prop}={settings[prop]}")
        
        # Time enabling
        start_time = settings.get('enable_start', 0.0)
        end_time = settings.get('enable_end', 10.0)
        params.append(f"enable=between(t,{start_time},{end_time})")
        
        filter_str = 'drawtext=' + ':'.join(params)
        filters.append(filter_str)
    
    return filters


def build_ffmpeg_cmd(input_video, output_path, csv_row, template):
    """Build complete ffmpeg command."""
    cmd = ['ffmpeg', '-y', '-i', str(input_video)]
    
    # Build filter chain
    filter_parts = []
    
    # Video scaling if specified
    video_config = template.get('video', {})
    if video_config.get('width') and video_config.get('height'):
        width = video_config['width']
        height = video_config['height']
        filter_parts.append(f"scale={width}:{height},setsar=1:1")
    
    # Add drawtext filters
    drawtext_filters = build_drawtext_filters(csv_row, template)
    filter_parts.extend(drawtext_filters)
    
    if filter_parts:
        filter_complex = ','.join(filter_parts)
        cmd.extend(['-filter_complex', filter_complex])
    
    # Audio and output settings
    cmd.extend(['-c:a', 'copy', str(output_path)])
    
    return cmd


def sanitize_filename(text):
    """Sanitize text for use in filename."""
    # Remove/replace problematic characters
    text = re.sub(r'[<>:"/\\|?*]', '_', str(text))
    text = re.sub(r'\s+', '_', text)  # Replace spaces with underscores
    text = text[:50]  # Limit length
    return text or 'clip'


def main():
    parser = argparse.ArgumentParser(description='Render video with text overlays from CSV data')
    parser.add_argument('--video', required=True, help='Input MP4 video file')
    parser.add_argument('--sheet', required=True, help='CSV file with data')
    parser.add_argument('--template', required=True, help='JSON template file')
    parser.add_argument('--outdir', required=True, help='Output directory')
    parser.add_argument('--row', type=int, default=0, help='CSV row index to render (default: 0)')
    
    args = parser.parse_args()
    
    # Validate inputs
    input_video = Path(args.video)
    if not input_video.exists():
        print(f"Error: Video file not found: {input_video}")
        sys.exit(1)
    
    # Load data
    csv_row = load_csv_row(args.sheet, args.row)
    template = load_template(args.template)
    
    # Prepare output
    output_dir = Path(args.outdir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    title = csv_row.get('title', 'clip')
    safe_title = sanitize_filename(title)
    output_filename = f"{timestamp}_{safe_title}.mp4"
    output_path = output_dir / output_filename
    
    # Build and execute ffmpeg command
    ffmpeg_cmd = build_ffmpeg_cmd(input_video, output_path, csv_row, template)
    
    print("Executing ffmpeg command:")
    print(' '.join(ffmpeg_cmd))
    print()
    
    try:
        result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode != 0:
            error_report = log_error(
                "FFMPEG_EXECUTION_ERROR",
                "FFmpeg command failed",
                context={
                    "Video_Path": str(input_video),
                    "Output_Path": str(output_path),
                    "Video_Exists": input_video.exists(),
                    "Output_Dir_Exists": output_path.parent.exists(),
                    "Template_Keys": list(template.keys()),
                    "CSV_Data_Keys": list(csv_row.keys()),
                    "FFmpeg_Return_Code": result.returncode
                },
                command=ffmpeg_cmd,
                stderr=result.stderr,
                stdout=result.stdout
            )
            print(error_report)
            sys.exit(1)
        else:
            print(f"Success! Output saved to: {output_path}")
            
    except subprocess.TimeoutExpired:
        error_report = log_error(
            "FFMPEG_TIMEOUT_ERROR",
            "FFmpeg command timed out after 300 seconds",
            context={
                "Video_Path": str(input_video),
                "Output_Path": str(output_path),
                "Timeout_Seconds": 300
            },
            command=ffmpeg_cmd
        )
        print(error_report)
        sys.exit(1)
    except FileNotFoundError:
        error_report = log_error(
            "FFMPEG_NOT_FOUND_ERROR",
            "FFmpeg not found. Please install ffmpeg and ensure it's in your PATH.",
            context={
                "PATH_Environment": os.environ.get('PATH', 'Not found'),
                "Current_Directory": os.getcwd()
            },
            command=ffmpeg_cmd
        )
        print(error_report)
        sys.exit(1)
    except Exception as e:
        error_report = log_error(
            "FFMPEG_UNEXPECTED_ERROR",
            f"Unexpected error running ffmpeg: {e}",
            context={
                "Video_Path": str(input_video),
                "Output_Path": str(output_path),
                "Exception_Type": type(e).__name__
            },
            command=ffmpeg_cmd
        )
        print(error_report)
        sys.exit(1)


if __name__ == '__main__':
    main()