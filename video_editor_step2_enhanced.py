#!/usr/bin/env python3
"""
Enhanced Video Editor Step 2: Template-based video processing with JSON templates

This enhanced version supports:
1. JSON templates for complex video layouts
2. Video scaling and positioning
3. Background colors/images
4. Multiple text overlays with variable substitution
5. Advanced positioning (top, center, bottom with offsets)
6. CSV data variable substitution ({{variable_name}})

Dependencies:
- moviepy (pip install moviepy)
- pathlib (built-in)

JSON Template Format:
{
  "video": {
    "scale": 0.7,  
    "position": {"x": "center", "y": "center"},
    "background": {"color": "#000000"}
  },
  "text_overlays": [
    {
      "content": "{{headline}}",
      "font": "Helvetica-Bold",
      "size": 36,
      "color": "#FFFFFF",
      "position": {"x": "center", "y": "top", "offsetY": 50},
      "shadow": {"color": "#000000", "x": 2, "y": 2}
    }
  ]
}

CSV Format:
filename,start_time,end_time,headline,subheadline
"video1.mp4",0.0,10.5,"Amazing Discovery!","Follow for More"

Usage:
    python video_editor_step2_enhanced.py --csv data.csv --template template.json --input ./downloads --output ./exports
"""

import argparse
import csv
import json
import os
import sys
import re
import traceback
import platform
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime


def log_detailed_error(error_type, error_msg, context=None, exception=None):
    """Generate comprehensive error report for troubleshooting"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    error_report = f"""
=== ENHANCED VIDEO EDITOR ERROR REPORT ===
Timestamp: {timestamp}
Error Type: {error_type}
Error Message: {error_msg}

=== SYSTEM INFORMATION ===
Platform: {platform.platform()}
Python Version: {platform.python_version()}
Current Working Directory: {os.getcwd()}
Script Location: {os.path.abspath(__file__)}

=== CONTEXT INFORMATION ==="""
    
    if context:
        for key, value in context.items():
            error_report += f"""
{key}: {value}"""
    
    # Add MoviePy status
    try:
        import moviepy
        error_report += f"""

=== MOVIEPY STATUS ===
MoviePy Available: Yes
MoviePy Version: {moviepy.__version__ if hasattr(moviepy, '__version__') else 'Unknown'}"""
    except ImportError:
        error_report += f"""

=== MOVIEPY STATUS ===
MoviePy Available: No
Installation Required: pip install moviepy"""
    except Exception as e:
        error_report += f"""

=== MOVIEPY STATUS ===
MoviePy Status: Error checking - {str(e)}"""
    
    # Add full traceback if available
    if exception or traceback.format_exc() != 'NoneType: None\n':
        error_report += f"""

=== PYTHON TRACEBACK ===
{traceback.format_exc() if not exception else str(exception)}"""
    
    error_report += f"""

=== TROUBLESHOOTING STEPS ===
1. Copy this entire error report for support
2. Ensure MoviePy is installed: pip install moviepy
3. Check that all file paths exist and are accessible
4. Verify CSV format matches template variables
5. Test with simpler template or shorter video clip

=== END ERROR REPORT ===
"""
    
    return error_report

try:
    from moviepy.editor import VideoFileClip, TextClip, CompositeVideoClip, ColorClip
    from moviepy.config import check_dependencies
except ImportError as e:
    print("Error: MoviePy not installed. Install with: pip install moviepy")
    print(f"Import error: {e}")
    sys.exit(1)


class EnhancedVideoEditor:
    """Enhanced video editor with JSON template support"""
    
    def __init__(self, input_dir: str, output_dir: str, template_path: str):
        """
        Initialize the enhanced video editor
        
        Args:
            input_dir: Directory containing source video files
            output_dir: Directory for exported videos
            template_path: Path to JSON template file
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.template_path = Path(template_path)
        
        # Create output directory if it doesn't exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Validate input directory
        if not self.input_dir.exists():
            raise FileNotFoundError(f"Input directory not found: {input_dir}")
        
        # Load template
        self.template = self.load_template()
    
    def load_template(self) -> Dict:
        """Load JSON template file"""
        if not self.template_path.exists():
            raise FileNotFoundError(f"Template file not found: {self.template_path}")
        
        try:
            with open(self.template_path, 'r', encoding='utf-8') as f:
                template = json.load(f)
                
            # Validate template structure
            if 'video' not in template:
                template['video'] = {}
            if 'text_overlays' not in template:
                template['text_overlays'] = []
                
            print(f"Loaded template with {len(template['text_overlays'])} text overlays")
            return template
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON template: {e}")
        except Exception as e:
            raise Exception(f"Error loading template: {e}")
    
    def load_csv_data(self, csv_path: str) -> List[Dict]:
        """Load video editing instructions from CSV file"""
        csv_file = Path(csv_path)
        if not csv_file.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")
        
        video_data = []
        
        try:
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                # Validate required columns
                required_cols = ['filename', 'start_time', 'end_time']
                if not all(col in reader.fieldnames for col in required_cols):
                    missing = [col for col in required_cols if col not in reader.fieldnames]
                    raise ValueError(f"Missing required columns in CSV: {missing}")
                
                print(f"Available CSV columns: {list(reader.fieldnames)}")
                
                for row_num, row in enumerate(reader, start=2):
                    try:
                        # Validate and clean basic data
                        filename = row['filename'].strip().strip('"')
                        start_time = float(row['start_time'])
                        end_time = float(row['end_time'])
                        
                        # Basic validation
                        if not filename:
                            print(f"Warning: Empty filename in row {row_num}, skipping")
                            continue
                            
                        if start_time >= end_time:
                            print(f"Warning: Invalid time range in row {row_num} ({start_time} >= {end_time}), skipping")
                            continue
                        
                        # Store all CSV data for template variable substitution
                        row_data = {
                            'filename': filename,
                            'start_time': start_time,
                            'end_time': end_time,
                            'row_num': row_num
                        }
                        
                        # Add all other columns as potential template variables
                        for col, value in row.items():
                            if col not in ['filename', 'start_time', 'end_time']:
                                row_data[col] = str(value).strip().strip('"')
                        
                        video_data.append(row_data)
                        
                    except (ValueError, KeyError) as e:
                        print(f"Warning: Error parsing row {row_num}: {e}, skipping")
                        continue
                        
        except Exception as e:
            raise Exception(f"Error reading CSV file: {e}")
        
        if not video_data:
            raise ValueError("No valid video data found in CSV file")
            
        print(f"Loaded {len(video_data)} video editing instructions from CSV")
        return video_data
    
    def substitute_variables(self, text: str, data: Dict) -> str:
        """Replace {{variable}} placeholders with data from CSV row"""
        def replace_var(match):
            var_name = match.group(1)
            return str(data.get(var_name, f"{{{{missing: {var_name}}}}}"))
        
        return re.sub(r'\{\{(\w+)\}\}', replace_var, text)
    
    def calculate_position(self, position_config: Dict, video_size: Tuple[int, int], 
                          text_size: Optional[Tuple[int, int]] = None) -> Tuple[int, int]:
        """
        Calculate actual pixel position from position configuration
        
        Args:
            position_config: Position configuration from template
            video_size: (width, height) of the video
            text_size: (width, height) of the text clip if available
            
        Returns:
            (x, y) position in pixels
        """
        video_width, video_height = video_size
        text_width = text_size[0] if text_size else 0
        text_height = text_size[1] if text_size else 0
        
        # X position
        x_pos = position_config.get('x', 'center')
        if x_pos == 'center':
            x = (video_width - text_width) // 2
        elif x_pos == 'left':
            x = position_config.get('offsetX', 50)
        elif x_pos == 'right':
            x = video_width - text_width - position_config.get('offsetX', 50)
        elif isinstance(x_pos, (int, float)):
            x = int(x_pos)
        else:
            x = (video_width - text_width) // 2  # Default to center
        
        # Y position
        y_pos = position_config.get('y', 'center')
        if y_pos == 'center':
            y = (video_height - text_height) // 2
        elif y_pos == 'top':
            y = position_config.get('offsetY', 50)
        elif y_pos == 'bottom':
            y = video_height - text_height - abs(position_config.get('offsetY', 50))
        elif isinstance(y_pos, (int, float)):
            y = int(y_pos)
        else:
            y = (video_height - text_height) // 2  # Default to center
        
        return (max(0, x), max(0, y))
    
    def create_text_overlay(self, overlay_config: Dict, video_duration: float, 
                           video_size: Tuple[int, int], csv_data: Dict) -> Optional[TextClip]:
        """
        Create a text overlay from template configuration
        
        Args:
            overlay_config: Text overlay configuration from template
            video_duration: Duration of the video clip
            video_size: (width, height) of the video
            csv_data: Data from CSV row for variable substitution
            
        Returns:
            TextClip object or None if creation failed
        """
        try:
            # Get text content with variable substitution
            content = overlay_config.get('content', '')
            if not content:
                return None
            
            text_content = self.substitute_variables(content, csv_data)
            if not text_content or text_content.startswith('{{missing:'):
                print(f"  Warning: Missing variable data for text: '{content}'")
                return None
            
            # Get text properties
            font = overlay_config.get('font', 'Helvetica')
            font_size = overlay_config.get('size', 36)
            color = overlay_config.get('color', '#FFFFFF')
            
            # Try to handle font variations
            font_variants = [
                font,
                font.replace('-Bold', ''),  # Remove -Bold suffix
                font.replace('-', ' '),     # Replace hyphens with spaces
                'Helvetica',               # Fallback to Helvetica
                'Arial'                    # Final fallback
            ]
            
            text_clip = None
            for font_variant in font_variants:
                try:
                    text_clip = TextClip(
                        text_content,
                        font=font_variant,
                        fontsize=font_size,
                        color=color,
                        method='caption',
                        size=(video_size[0] * 0.8, None),  # Max width 80% of video
                        align='center'
                    ).set_duration(video_duration)
                    
                    print(f"    Using font: {font_variant}")
                    break
                except Exception:
                    continue
            
            if text_clip is None:
                print(f"  Warning: Could not create text clip with any font variant")
                return None
            
            # Add shadow if configured
            shadow_config = overlay_config.get('shadow')
            if shadow_config:
                shadow_color = shadow_config.get('color', '#000000')
                shadow_x = shadow_config.get('x', 2)
                shadow_y = shadow_config.get('y', 2)
                
                # Create shadow clip
                try:
                    shadow_clip = TextClip(
                        text_content,
                        font=font_variants[0] if font_variants else 'Helvetica',
                        fontsize=font_size,
                        color=shadow_color,
                        method='caption',
                        size=(video_size[0] * 0.8, None),
                        align='center'
                    ).set_duration(video_duration)
                    
                    # Position shadow offset from main text
                    text_pos = self.calculate_position(
                        overlay_config.get('position', {}), 
                        video_size, 
                        text_clip.size
                    )
                    shadow_pos = (text_pos[0] + shadow_x, text_pos[1] + shadow_y)
                    
                    shadow_clip = shadow_clip.set_position(shadow_pos)
                    text_clip = text_clip.set_position(text_pos)
                    
                    # Composite shadow and text
                    return CompositeVideoClip([shadow_clip, text_clip], size=video_size)
                    
                except Exception as e:
                    print(f"  Warning: Could not create shadow, using plain text: {e}")
            
            # Position text without shadow
            position_config = overlay_config.get('position', {})
            text_position = self.calculate_position(position_config, video_size, text_clip.size)
            text_clip = text_clip.set_position(text_position)
            
            return text_clip
            
        except Exception as e:
            print(f"  Error creating text overlay: {e}")
            return None
    
    def process_video(self, video_data: Dict) -> Optional[str]:
        """
        Process a single video using the JSON template
        
        Args:
            video_data: Dictionary containing video processing instructions and CSV data
            
        Returns:
            Path to exported video file, or None if processing failed
        """
        filename = video_data['filename']
        start_time = video_data['start_time']
        end_time = video_data['end_time']
        row_num = video_data['row_num']
        
        # Find input video file
        input_path = self.input_dir / filename
        if not input_path.exists():
            print(f"Error: Video file not found: {input_path}")
            return None
        
        print(f"Processing: {filename} ({start_time}s - {end_time}s)")
        
        try:
            # Load video clip
            video_clip = VideoFileClip(str(input_path))
            
            # Validate time ranges
            video_duration = video_clip.duration
            if end_time > video_duration:
                print(f"  Warning: End time ({end_time}s) exceeds video duration ({video_duration:.2f}s)")
                end_time = video_duration
            
            if start_time >= video_duration:
                print(f"  Error: Start time ({start_time}s) exceeds video duration ({video_duration:.2f}s)")
                video_clip.close()
                return None
            
            # Trim video
            trimmed_clip = video_clip.subclip(start_time, end_time)
            trim_duration = trimmed_clip.duration
            original_size = trimmed_clip.size
            
            print(f"  - Trimmed to {trim_duration:.2f}s duration")
            print(f"  - Original size: {original_size}")
            
            # Apply video transformations from template
            video_config = self.template.get('video', {})
            final_clip = trimmed_clip
            
            # Scale video if specified
            scale = video_config.get('scale', 1.0)
            if scale != 1.0:
                final_clip = final_clip.resize(scale)
                print(f"  - Scaled by {scale} to {final_clip.size}")
            
            # Create background if needed
            background_config = video_config.get('background', {})
            if background_config and scale < 1.0:
                bg_color = background_config.get('color', '#000000')
                background = ColorClip(
                    size=original_size, 
                    color=bg_color
                ).set_duration(trim_duration)
                
                # Position scaled video
                position_config = video_config.get('position', {'x': 'center', 'y': 'center'})
                video_pos = self.calculate_position(position_config, original_size, final_clip.size)
                final_clip = final_clip.set_position(video_pos)
                
                # Composite video on background
                final_clip = CompositeVideoClip([background, final_clip], size=original_size)
                print(f"  - Added background: {bg_color}")
            
            # Create text overlays
            overlay_clips = [final_clip]
            text_overlays = self.template.get('text_overlays', [])
            
            for i, overlay_config in enumerate(text_overlays):
                print(f"  - Creating text overlay {i+1}/{len(text_overlays)}")
                text_clip = self.create_text_overlay(
                    overlay_config, 
                    trim_duration, 
                    final_clip.size if hasattr(final_clip, 'size') else original_size,
                    video_data
                )
                
                if text_clip:
                    overlay_clips.append(text_clip)
                    content_preview = self.substitute_variables(
                        overlay_config.get('content', ''), 
                        video_data
                    )[:30]
                    print(f"    ✓ Added: '{content_preview}...'")
                else:
                    print(f"    ✗ Failed to create text overlay")
            
            # Composite all clips
            if len(overlay_clips) > 1:
                final_clip = CompositeVideoClip(
                    overlay_clips, 
                    size=final_clip.size if hasattr(final_clip, 'size') else original_size
                )
                print(f"  - Composited {len(overlay_clips)-1} text overlays")
            
            # Generate output filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            name_part = Path(filename).stem
            output_filename = f"{timestamp}_{name_part}_templated.mp4"
            output_path = self.output_dir / output_filename
            
            # Export video
            print(f"  - Exporting to: {output_path}")
            
            final_clip.write_videofile(
                str(output_path),
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True,
                verbose=False,
                logger=None
            )
            
            # Clean up clips
            video_clip.close()
            trimmed_clip.close()
            if hasattr(final_clip, 'close'):
                final_clip.close()
            for clip in overlay_clips[1:]:  # Skip the main video clip
                if hasattr(clip, 'close'):
                    clip.close()
            
            print(f"  ✅ Successfully exported: {output_filename}")
            return str(output_path)
            
        except Exception as e:
            print(f"  ❌ Error processing {filename}: {str(e)}")
            return None
    
    def process_batch(self, csv_path: str) -> Dict[str, List[str]]:
        """Process multiple videos from CSV file using template"""
        print(f"Starting template-based batch processing")
        print(f"Template: {self.template_path}")
        print(f"CSV: {csv_path}")
        print(f"Input directory: {self.input_dir}")
        print(f"Output directory: {self.output_dir}")
        print("-" * 60)
        
        # Load video data from CSV
        try:
            video_data_list = self.load_csv_data(csv_path)
        except Exception as e:
            print(f"Failed to load CSV data: {e}")
            return {'success': [], 'failed': []}
        
        results = {'success': [], 'failed': []}
        
        # Process each video
        for i, video_data in enumerate(video_data_list, 1):
            print(f"\n[{i}/{len(video_data_list)}] ", end="")
            
            output_path = self.process_video(video_data)
            
            if output_path:
                results['success'].append(output_path)
            else:
                results['failed'].append(video_data['filename'])
        
        # Print summary
        print("\n" + "=" * 60)
        print("TEMPLATE-BASED PROCESSING COMPLETE")
        print(f"✅ Successful: {len(results['success'])}")
        print(f"❌ Failed: {len(results['failed'])}")
        
        if results['success']:
            print("\nSuccessfully processed:")
            for path in results['success']:
                print(f"  - {Path(path).name}")
        
        if results['failed']:
            print("\nFailed to process:")
            for filename in results['failed']:
                print(f"  - {filename}")
        
        return results


def create_sample_template(template_path: str):
    """Create a sample JSON template file"""
    template = {
        "video": {
            "scale": 0.7,
            "position": {
                "x": "center",
                "y": "center"
            },
            "background": {
                "color": "#000000"
            }
        },
        "text_overlays": [
            {
                "content": "{{headline}}",
                "font": "Helvetica-Bold",
                "size": 36,
                "color": "#FFFFFF",
                "position": {
                    "x": "center",
                    "y": "top",
                    "offsetY": 50
                },
                "shadow": {
                    "color": "#000000",
                    "x": 2,
                    "y": 2
                }
            },
            {
                "content": "{{subheadline}}",
                "font": "Helvetica",
                "size": 24,
                "color": "#DDDDDD",
                "position": {
                    "x": "center",
                    "y": "bottom",
                    "offsetY": -50
                },
                "shadow": {
                    "color": "#000000",
                    "x": 1,
                    "y": 1
                }
            }
        ]
    }
    
    with open(template_path, 'w', encoding='utf-8') as f:
        json.dump(template, f, indent=2)
    
    print(f"Sample template created: {template_path}")


def create_sample_csv(csv_path: str):
    """Create a sample CSV file for template testing"""
    sample_data = [
        ['filename', 'start_time', 'end_time', 'headline', 'subheadline'],
        ['sample_video.mp4', '0.0', '10.5', 'Amazing Discovery!', 'Follow for More'],
        ['another_video.mp4', '5.2', '15.8', 'Pro Tips Inside', 'Subscribe Now'],
        ['third_video.mp4', '2.0', '12.0', 'Game Changer', 'Don\'t Miss Out']
    ]
    
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerows(sample_data)
    
    print(f"Sample CSV created: {csv_path}")


def main():
    """Main function for command-line usage"""
    parser = argparse.ArgumentParser(description='Enhanced Video Editor: Template-based video processing')
    parser.add_argument('--csv', required=True, help='Path to CSV file with video instructions')
    parser.add_argument('--template', required=True, help='Path to JSON template file')
    parser.add_argument('--input', default='./downloads', help='Input directory with video files')
    parser.add_argument('--output', default='./exports', help='Output directory for processed videos')
    parser.add_argument('--create-samples', action='store_true', help='Create sample template and CSV files')
    
    args = parser.parse_args()
    
    # Create sample files if requested
    if args.create_samples:
        create_sample_template('sample_template.json')
        create_sample_csv('sample_template_data.csv')
        print("\nSample files created:")
        print("1. Edit 'sample_template.json' to customize video layout")
        print("2. Edit 'sample_template_data.csv' with your video data")
        print("3. Run: python {} --csv sample_template_data.csv --template sample_template.json".format(sys.argv[0]))
        return
    
    # Check dependencies
    try:
        check_dependencies()
    except Exception as e:
        print(f"MoviePy dependency check failed: {e}")
        print("You may need to install additional codecs")
    
    # Initialize enhanced video editor
    try:
        editor = EnhancedVideoEditor(args.input, args.output, args.template)
        
        # Process videos from CSV with template
        results = editor.process_batch(args.csv)
        
        # Exit with appropriate code
        if results['failed']:
            sys.exit(1)
        else:
            sys.exit(0)
            
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()