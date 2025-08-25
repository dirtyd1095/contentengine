#!/usr/bin/env python3
"""
Video Editor Step 2: Import clips + overlay text from spreadsheet

This script handles:
1. Loading local video clips from downloads folder
2. Reading CSV with video filename, start/end times, and overlay text
3. Trimming videos based on timestamps
4. Adding Apple-style text overlays with clean white text + drop shadow
5. Exporting results to local folder

Dependencies:
- moviepy (pip install moviepy)
- pandas (pip install pandas) - for easier CSV handling
- pathlib (built-in)

CSV Format Expected:
filename,start_time,end_time,overlay_text
"video1.mp4",0.0,10.5,"Amazing Discovery!"
"video2.mp4",5.2,15.8,"Follow for More Tips"

Usage:
    python video_editor_step2.py --csv data.csv --input ./downloads --output ./exports
"""

import argparse
import csv
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

try:
    from moviepy.editor import VideoFileClip, TextClip, CompositeVideoClip
    from moviepy.config import check_dependencies
except ImportError as e:
    print("Error: MoviePy not installed. Install with: pip install moviepy")
    print(f"Import error: {e}")
    sys.exit(1)


class VideoEditor:
    """Handles video editing operations with text overlays"""
    
    def __init__(self, input_dir: str, output_dir: str):
        """
        Initialize the video editor
        
        Args:
            input_dir: Directory containing source video files
            output_dir: Directory for exported videos
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        
        # Create output directory if it doesn't exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Validate input directory
        if not self.input_dir.exists():
            raise FileNotFoundError(f"Input directory not found: {input_dir}")
    
    def load_csv_data(self, csv_path: str) -> List[Dict]:
        """
        Load video editing instructions from CSV file
        
        Args:
            csv_path: Path to CSV file
            
        Returns:
            List of dictionaries with video editing instructions
        """
        csv_file = Path(csv_path)
        if not csv_file.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")
        
        video_data = []
        
        try:
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                # Validate required columns
                required_cols = ['filename', 'start_time', 'end_time', 'overlay_text']
                if not all(col in reader.fieldnames for col in required_cols):
                    missing = [col for col in required_cols if col not in reader.fieldnames]
                    raise ValueError(f"Missing required columns in CSV: {missing}")
                
                for row_num, row in enumerate(reader, start=2):  # Start at 2 for header
                    try:
                        # Validate and clean data
                        filename = row['filename'].strip().strip('"')
                        start_time = float(row['start_time'])
                        end_time = float(row['end_time'])
                        overlay_text = row['overlay_text'].strip().strip('"')
                        
                        # Basic validation
                        if not filename:
                            print(f"Warning: Empty filename in row {row_num}, skipping")
                            continue
                            
                        if start_time >= end_time:
                            print(f"Warning: Invalid time range in row {row_num} ({start_time} >= {end_time}), skipping")
                            continue
                            
                        if not overlay_text:
                            print(f"Warning: Empty overlay text in row {row_num}, skipping")
                            continue
                        
                        video_data.append({
                            'filename': filename,
                            'start_time': start_time,
                            'end_time': end_time,
                            'overlay_text': overlay_text,
                            'row_num': row_num
                        })
                        
                    except (ValueError, KeyError) as e:
                        print(f"Warning: Error parsing row {row_num}: {e}, skipping")
                        continue
                        
        except Exception as e:
            raise Exception(f"Error reading CSV file: {e}")
        
        if not video_data:
            raise ValueError("No valid video data found in CSV file")
            
        print(f"Loaded {len(video_data)} video editing instructions from CSV")
        return video_data
    
    def create_text_overlay(self, text: str, video_duration: float, video_size: tuple) -> TextClip:
        """
        Create an Apple-style text overlay with clean white text and drop shadow
        
        Args:
            text: Text to overlay
            video_duration: Duration of the video clip
            video_size: (width, height) of the video
            
        Returns:
            TextClip object with styling applied
        """
        # Apple-style text configuration
        font_size = min(video_size) // 12  # Responsive font size based on video dimensions
        font_size = max(font_size, 40)  # Minimum readable size
        font_size = min(font_size, 120)  # Maximum size
        
        # Try to use system fonts (Apple-style preferences)
        apple_fonts = [
            'SF Pro Display',  # macOS
            'Helvetica Neue',  # macOS/Windows
            'Helvetica',       # macOS/Linux
            'Segoe UI',        # Windows
            'Arial'            # Fallback
        ]
        
        font = 'Arial'  # Default fallback
        for apple_font in apple_fonts:
            try:
                # Test font by creating a small text clip
                test_clip = TextClip("test", font=apple_font, fontsize=20)
                font = apple_font
                break
            except:
                continue
        
        print(f"Using font: {font}, size: {font_size}")
        
        # Create main text clip (white text)
        text_clip = TextClip(
            text,
            font=font,
            fontsize=font_size,
            color='white',
            stroke_color='black',
            stroke_width=2,
            method='caption',
            size=(video_size[0] * 0.8, None),  # 80% of video width for text wrapping
            align='center'
        ).set_duration(video_duration)
        
        # Position text at bottom third of video (Apple-style positioning)
        text_clip = text_clip.set_position(('center', video_size[1] * 0.75))
        
        return text_clip
    
    def process_video(self, video_data: Dict) -> Optional[str]:
        """
        Process a single video: trim and add text overlay
        
        Args:
            video_data: Dictionary containing video processing instructions
            
        Returns:
            Path to exported video file, or None if processing failed
        """
        filename = video_data['filename']
        start_time = video_data['start_time']
        end_time = video_data['end_time']
        overlay_text = video_data['overlay_text']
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
                print(f"Warning: End time ({end_time}s) exceeds video duration ({video_duration:.2f}s)")
                end_time = video_duration
            
            if start_time >= video_duration:
                print(f"Error: Start time ({start_time}s) exceeds video duration ({video_duration:.2f}s)")
                video_clip.close()
                return None
            
            # Trim video
            trimmed_clip = video_clip.subclip(start_time, end_time)
            trim_duration = trimmed_clip.duration
            
            print(f"  - Trimmed to {trim_duration:.2f}s duration")
            
            # Create text overlay
            text_overlay = self.create_text_overlay(
                overlay_text, 
                trim_duration, 
                trimmed_clip.size
            )
            
            print(f"  - Added text overlay: '{overlay_text}'")
            
            # Composite video with text overlay
            final_clip = CompositeVideoClip([trimmed_clip, text_overlay])
            
            # Generate output filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            name_part = Path(filename).stem  # Remove extension
            output_filename = f"{timestamp}_{name_part}_edited.mp4"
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
                logger=None  # Suppress MoviePy logs
            )
            
            # Clean up clips to free memory
            video_clip.close()
            trimmed_clip.close()
            text_overlay.close()
            final_clip.close()
            
            print(f"  ✅ Successfully exported: {output_filename}")
            return str(output_path)
            
        except Exception as e:
            print(f"  ❌ Error processing {filename}: {str(e)}")
            # Try to clean up on error
            try:
                if 'video_clip' in locals():
                    video_clip.close()
                if 'trimmed_clip' in locals():
                    trimmed_clip.close()
                if 'text_overlay' in locals():
                    text_overlay.close()
                if 'final_clip' in locals():
                    final_clip.close()
            except:
                pass
            return None
    
    def process_batch(self, csv_path: str) -> Dict[str, List[str]]:
        """
        Process multiple videos from CSV file
        
        Args:
            csv_path: Path to CSV file with video instructions
            
        Returns:
            Dictionary with 'success' and 'failed' lists of filenames
        """
        print(f"Starting batch processing from: {csv_path}")
        print(f"Input directory: {self.input_dir}")
        print(f"Output directory: {self.output_dir}")
        print("-" * 50)
        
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
        print("\n" + "=" * 50)
        print("BATCH PROCESSING COMPLETE")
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


def create_sample_csv(csv_path: str):
    """Create a sample CSV file for testing"""
    sample_data = [
        ['filename', 'start_time', 'end_time', 'overlay_text'],
        ['sample_video.mp4', '0.0', '10.5', 'Amazing Discovery!'],
        ['another_video.mp4', '5.2', '15.8', 'Follow for More Tips'],
        ['third_video.mp4', '2.0', '12.0', 'Subscribe Now!']
    ]
    
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerows(sample_data)
    
    print(f"Sample CSV created: {csv_path}")


def main():
    """Main function for command-line usage"""
    parser = argparse.ArgumentParser(description='Video Editor Step 2: Trim videos and add text overlays from CSV')
    parser.add_argument('--csv', required=True, help='Path to CSV file with video instructions')
    parser.add_argument('--input', default='./downloads', help='Input directory with video files (default: ./downloads)')
    parser.add_argument('--output', default='./exports', help='Output directory for processed videos (default: ./exports)')
    parser.add_argument('--create-sample', action='store_true', help='Create a sample CSV file')
    
    args = parser.parse_args()
    
    # Create sample CSV if requested
    if args.create_sample:
        create_sample_csv('sample_video_data.csv')
        print("Sample CSV created as 'sample_video_data.csv'")
        print("Edit this file with your video filenames, times, and text, then run:")
        print(f"python {sys.argv[0]} --csv sample_video_data.csv")
        return
    
    # Check dependencies
    try:
        check_dependencies()
    except Exception as e:
        print(f"MoviePy dependency check failed: {e}")
        print("You may need to install additional codecs or dependencies")
    
    # Initialize video editor
    try:
        editor = VideoEditor(args.input, args.output)
        
        # Process videos from CSV
        results = editor.process_batch(args.csv)
        
        # Exit with appropriate code
        if results['failed']:
            sys.exit(1)  # Some failures occurred
        else:
            sys.exit(0)  # All successful
            
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()