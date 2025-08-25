import yt_dlp
import os
import tempfile
import re
import requests
from bs4 import BeautifulSoup
import json
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime


@dataclass
class PlatformDownloadCriteria:
    """Platform-specific download criteria"""
    max_duration: Optional[int] = None  # seconds
    min_duration: Optional[int] = None  # seconds
    max_file_size: Optional[int] = None  # MB
    preferred_quality: str = "best"
    format_preference: List[str] = None
    
    def __post_init__(self):
        if self.format_preference is None:
            self.format_preference = ['mp4', 'webm', 'mkv']


@dataclass
class VideoInfo:
    """Standardized video information across all platforms"""
    id: str
    title: str
    url: str
    thumbnail_url: Optional[str] = None
    duration: Optional[int] = None  # in seconds
    view_count: Optional[int] = None
    uploader: Optional[str] = None
    upload_date: Optional[str] = None
    description: Optional[str] = None
    platform: str = "unknown"
    extra_info: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.extra_info is None:
            self.extra_info = {}


class PlatformExtractor(ABC):
    """Abstract base class for all platform video extractors"""
    
    def __init__(self):
        self.temp_dir = tempfile.mkdtemp()
        self.platform_name = "unknown"
        self.download_criteria = self._get_default_download_criteria()
    
    def _get_default_download_criteria(self) -> PlatformDownloadCriteria:
        """Get default download criteria for this platform"""
        return PlatformDownloadCriteria(
            max_duration=600,  # 10 minutes default
            preferred_quality="best",
            format_preference=['mp4', 'webm', 'mkv']
        )
    
    def set_download_criteria(self, criteria: PlatformDownloadCriteria):
        """Set custom download criteria for this platform"""
        self.download_criteria = criteria
    
    def get_download_criteria(self) -> PlatformDownloadCriteria:
        """Get current download criteria for this platform"""
        return self.download_criteria
    
    @abstractmethod
    def detect_url_type(self, url: str) -> str:
        """Detect the type of URL (channel, playlist, individual video, etc.)"""
        pass
    
    @abstractmethod
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """
        Extract video information from a source
        
        Args:
            source: URL or identifier for the video source
            max_videos: Maximum number of videos to return
            **kwargs: Platform-specific parameters
            
        Returns:
            List of VideoInfo objects
        """
        pass
    
    @abstractmethod
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """
        Download a single video
        
        Args:
            video_info: VideoInfo object containing video details
            output_path: Optional output path for the video
            
        Returns:
            Tuple of (downloaded_file_path, error_message)
        """
        pass
    
    def get_video_metadata(self, url: str) -> Optional[VideoInfo]:
        """Get metadata for a single video without downloading"""
        try:
            # Use platform-specific options if available (for YouTube)
            if hasattr(self, '_get_base_ydl_options'):
                ydl_opts = self._get_base_ydl_options()
                ydl_opts['extract_flat'] = False
            else:
                ydl_opts = {
                    'quiet': True,
                    'no_warnings': True,
                    'extract_flat': False,
                    'ignoreerrors': True,
                    'sleep_interval': 0.5,
                }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    return self._convert_to_video_info(info)
        except Exception as e:
            print(f"Error getting metadata for {url}: {e}")
        return None
    
    def _convert_to_video_info(self, yt_dlp_info: dict) -> VideoInfo:
        """Convert yt-dlp info dict to VideoInfo object"""
        return VideoInfo(
            id=yt_dlp_info.get('id', 'unknown'),
            title=yt_dlp_info.get('title', 'Unknown Title'),
            url=yt_dlp_info.get('webpage_url', yt_dlp_info.get('url', '')),
            thumbnail_url=yt_dlp_info.get('thumbnail'),
            duration=yt_dlp_info.get('duration'),
            view_count=yt_dlp_info.get('view_count'),
            uploader=yt_dlp_info.get('uploader') or yt_dlp_info.get('channel'),
            upload_date=yt_dlp_info.get('upload_date'),
            description=yt_dlp_info.get('description'),
            platform=self.platform_name,
            extra_info=yt_dlp_info
        )
    
    def cleanup(self):
        """Clean up temporary files"""
        try:
            import shutil
            shutil.rmtree(self.temp_dir)
        except:
            pass


class YouTubeExtractor(PlatformExtractor):
    """YouTube and YouTube Shorts extractor"""
    
    def __init__(self):
        super().__init__()
        self.platform_name = "youtube"
    
    def _get_anti_403_headers(self) -> dict:
        """Get headers to avoid 403 Forbidden errors"""
        return {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0',
            'Referer': 'https://www.youtube.com/',
            'Origin': 'https://www.youtube.com',
        }
    
    def _get_base_ydl_options(self, for_download: bool = False) -> dict:
        """Get base yt-dlp options with anti-403 measures and JSON error handling"""
        options = {
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'http_headers': self._get_anti_403_headers(),
            'sleep_interval': 1 if for_download else 0.5,
            'max_sleep_interval': 5 if for_download else 2,
            'retries': 10 if for_download else 3,
            'fragment_retries': 10 if for_download else 5,
            'skip_unavailable_fragments': True,
            'keep_fragments': False,
            'extractor_retries': 3,
            'file_access_retries': 3,
            # JSON parsing error fixes
            'extractor_args': {
                'youtube': {
                    'skip': ['translated_subs'],
                    'player_client': ['android', 'web'],
                    'player_skip': ['configs'],
                }
            },
            # Force IPv4 to avoid IPv6 issues
            'force_ipv4': True,
            # Use mobile user agent as fallback
            'geo_bypass': True,
        }
        
        if for_download:
            options.update({
                'writeinfojson': False,
                'writeautomaticsub': False,
                'writesubtitles': False,
                'writethumbnail': False,
            })
        
        return options
    
    def _get_default_download_criteria(self) -> PlatformDownloadCriteria:
        """Get YouTube-specific default criteria"""
        return PlatformDownloadCriteria(
            max_duration=1800,  # 30 minutes for YouTube
            min_duration=1,     # 1 second minimum
            max_file_size=500,  # 500MB
            preferred_quality="best[height<=1080]",
            format_preference=['mp4', 'webm', 'mkv']
        )
    
    def detect_url_type(self, url: str) -> str:
        """Detect YouTube URL type"""
        if 'youtube.com/shorts/' in url or 'youtu.be/' in url:
            return "shorts"
        elif 'youtube.com/channel/' in url or 'youtube.com/c/' in url or 'youtube.com/@' in url:
            return "channel"
        elif 'youtube.com/playlist' in url:
            return "playlist"
        elif 'youtube.com/watch' in url:
            return "video"
        else:
            return "unknown"
    
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """Get videos from YouTube source with robust fallback strategies"""
        videos = []
        url_type = self.detect_url_type(source)
        
        # Strategy 1: Try with current working options (based on successful simple test)
        try:
            print("Trying simple extraction...")
            videos = self._extract_simple_method(source, url_type, max_videos, **kwargs)
            if videos:
                print(f"SUCCESS: Simple method found {len(videos)} videos")
                return videos
        except Exception as e:
            print(f"Simple method failed: {e}")
        
        # Strategy 2: Try individual video if it's a direct video/shorts URL
        if url_type in ["video", "shorts"]:
            try:
                print("Trying direct video extraction...")
                videos = self._extract_single_video(source)
                if videos:
                    print(f"SUCCESS: Direct extraction found {len(videos)} videos")
                    return videos
            except Exception as e:
                print(f"Direct extraction failed: {e}")
        
        # Strategy 3: Try alternative channel URL formats
        if url_type == "channel":
            try:
                print("Trying alternative channel extraction...")
                videos = self._extract_channel_alternative(source, max_videos)
                if videos:
                    print(f"SUCCESS: Alternative channel method found {len(videos)} videos")
                    return videos
            except Exception as e:
                print(f"Alternative channel method failed: {e}")
        
        print("All extraction methods failed")
        return videos
    
    def _extract_simple_method(self, source: str, url_type: str, max_videos: int, **kwargs) -> List[VideoInfo]:
        """Simple extraction method based on working test"""
        videos = []
        
        # Use the same simple options that worked in our test
        ydl_opts = {
            'quiet': True,
            'extract_flat': True,
            'no_warnings': True,
            'playlistend': max_videos,
            'ignoreerrors': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(source, download=False)
            
            if info and 'entries' in info:
                for entry in info['entries']:
                    if entry and len(videos) < max_videos:
                        video_info = self._create_video_info_from_entry(entry)
                        if video_info:
                            videos.append(video_info)
            elif info:
                # Single video
                video_info = self._convert_to_video_info(info)
                videos.append(video_info)
        
        return videos
    
    def _extract_single_video(self, source: str) -> List[VideoInfo]:
        """Extract single video/shorts directly"""
        videos = []
        
        ydl_opts = {
            'quiet': True,
            'extract_flat': False,  # Get full info for single video
            'no_warnings': True,
            'ignoreerrors': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(source, download=False)
            
            if info:
                video_info = self._convert_to_video_info(info)
                videos.append(video_info)
        
        return videos
    
    def _extract_channel_alternative(self, source: str, max_videos: int) -> List[VideoInfo]:
        """Try alternative channel extraction methods"""
        videos = []
        
        # Try different channel URL formats
        alternative_urls = []
        
        if 'youtube.com/@' in source:
            # Convert @username format to different formats
            username = source.split('@')[1].split('/')[0]
            alternative_urls = [
                f"https://www.youtube.com/@{username}/videos",  # Try videos instead of shorts
                f"https://www.youtube.com/c/{username}/videos",
                f"https://www.youtube.com/@{username}",  # Just the main channel
            ]
        elif '/shorts' in source:
            # Remove /shorts and try main channel
            base_url = source.replace('/shorts', '')
            alternative_urls = [
                f"{base_url}/videos",
                base_url,
            ]
        
        for alt_url in alternative_urls:
            try:
                print(f"Trying alternative URL: {alt_url}")
                
                ydl_opts = {
                    'quiet': True,
                    'extract_flat': True,
                    'no_warnings': True,
                    'playlistend': max_videos,
                    'ignoreerrors': True,
                }
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(alt_url, download=False)
                    
                    if info and 'entries' in info and info['entries']:
                        for entry in info['entries']:
                            if entry and len(videos) < max_videos:
                                video_info = self._create_video_info_from_entry(entry)
                                if video_info:
                                    videos.append(video_info)
                        
                        if videos:
                            print(f"SUCCESS with {alt_url}")
                            break
                            
            except Exception as e:
                print(f"Alternative URL {alt_url} failed: {e}")
                continue
        
        return videos
    
    def _extract_with_standard_method(self, source: str, url_type: str, max_videos: int, **kwargs) -> List[VideoInfo]:
        """Standard extraction method"""
        videos = []
        
        # Configure yt-dlp options with anti-403 measures
        ydl_opts = self._get_base_ydl_options()
        ydl_opts.update({
            'extract_flat': True,
            'playlistend': max_videos,
        })
        
        # Add filters for shorts
        shorts_only = kwargs.get('shorts_only', False)
        if shorts_only:
            ydl_opts['match_filter'] = lambda info: None if (info.get('duration') and info['duration'] <= 60) else "Not a short video"
        
        # Apply platform-specific duration filters
        if self.download_criteria.max_duration and not shorts_only:
            existing_filter = ydl_opts.get('match_filter')
            def duration_filter(info):
                if existing_filter:
                    result = existing_filter(info)
                    if result is not None:
                        return result
                duration = info.get('duration')
                if duration and duration > self.download_criteria.max_duration:
                    return f"Video too long ({duration}s > {self.download_criteria.max_duration}s)"
                return None
            ydl_opts['match_filter'] = duration_filter
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            if url_type == "channel":
                # For channels, we want to get shorts specifically
                shorts_url = self._get_channel_shorts_url(source)
                if shorts_url:
                    info = ydl.extract_info(shorts_url, download=False)
                else:
                    info = ydl.extract_info(source, download=False)
            else:
                info = ydl.extract_info(source, download=False)
            
            if info and 'entries' in info:
                for entry in info['entries']:
                    if entry and len(videos) < max_videos:
                        # Get full metadata for each video
                        video_info = self._get_full_video_info(entry)
                        if video_info:
                            videos.append(video_info)
            elif info:
                # Single video
                video_info = self._convert_to_video_info(info)
                videos.append(video_info)
        
        return videos
    
    def _extract_with_mobile_fallback(self, source: str, url_type: str, max_videos: int, **kwargs) -> List[VideoInfo]:
        """Mobile user-agent fallback method"""
        videos = []
        
        # Mobile-specific options
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'extract_flat': True,
            'playlistend': max_videos,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Referer': 'https://m.youtube.com/',
            },
            'sleep_interval': 2,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android'],
                    'skip': ['dash', 'hls'],
                }
            },
            'force_ipv4': True,
        }
        
        # Try to use mobile version of URLs
        mobile_source = source.replace('www.youtube.com', 'm.youtube.com')
        if 'youtube.com/@' in mobile_source:
            # Convert @username format to mobile-compatible format
            mobile_source = mobile_source.replace('youtube.com/@', 'youtube.com/c/')
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(mobile_source, download=False)
            
            if info and 'entries' in info:
                for entry in info['entries']:
                    if entry and len(videos) < max_videos:
                        video_info = self._create_video_info_from_entry(entry)
                        if video_info:
                            videos.append(video_info)
            elif info:
                video_info = self._convert_to_video_info(info)
                videos.append(video_info)
        
        return videos
    
    def _extract_with_direct_api_fallback(self, source: str, url_type: str, max_videos: int, **kwargs) -> List[VideoInfo]:
        """Direct API fallback method for when JSON parsing fails"""
        videos = []
        
        # Minimal options for basic extraction
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'extract_flat': False,  # Try full extraction
            'playlistend': min(max_videos, 10),  # Limit for fallback
            'http_headers': {
                'User-Agent': 'yt-dlp/2023.12.30',  # Use yt-dlp user agent
            },
            'sleep_interval': 3,
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'web_embedded'],
                    'skip': ['dash', 'hls', 'translated_subs'],
                }
            },
            'format': 'worst',  # Use worst quality for faster extraction
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                if url_type == "shorts" or "shorts" in source:
                    # For shorts, try individual video extraction
                    info = ydl.extract_info(source, download=False)
                    if info:
                        video_info = self._convert_to_video_info(info)
                        videos.append(video_info)
                else:
                    # For channels/playlists, try with limited extraction
                    info = ydl.extract_info(source, download=False)
                    if info and 'entries' in info:
                        for entry in list(info['entries'])[:max_videos]:
                            if entry:
                                video_info = self._create_video_info_from_entry(entry)
                                if video_info:
                                    videos.append(video_info)
        except Exception as e:
            # Last resort: create a single video info from URL if it's a direct video
            if url_type in ["video", "shorts"]:
                video_id = self._extract_video_id_from_url(source)
                if video_id:
                    videos.append(VideoInfo(
                        id=video_id,
                        title=f"YouTube Video {video_id}",
                        url=source,
                        platform=self.platform_name,
                        extra_info={'fallback_extraction': True}
                    ))
        
        return videos
    
    def _create_video_info_from_entry(self, entry: dict) -> Optional[VideoInfo]:
        """Create VideoInfo from basic entry data (fallback method)"""
        if not entry:
            return None
            
        video_id = entry.get('id', 'unknown')
        title = entry.get('title', entry.get('alt_title', f'YouTube Video {video_id}'))
        url = entry.get('url') or f"https://www.youtube.com/watch?v={video_id}"
        
        return VideoInfo(
            id=video_id,
            title=title,
            url=url,
            thumbnail_url=entry.get('thumbnail'),
            duration=entry.get('duration'),
            view_count=entry.get('view_count'),
            uploader=entry.get('uploader') or entry.get('channel'),
            upload_date=entry.get('upload_date'),
            platform=self.platform_name,
            extra_info=entry
        )
    
    def _extract_video_id_from_url(self, url: str) -> Optional[str]:
        """Extract video ID from YouTube URL"""
        import re
        
        patterns = [
            r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([a-zA-Z0-9_-]{11})',
            r'youtube\.com/embed/([a-zA-Z0-9_-]{11})',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        return None
    
    def _get_channel_shorts_url(self, channel_url: str) -> Optional[str]:
        """Convert channel URL to shorts URL"""
        # Extract channel identifier
        if 'youtube.com/@' in channel_url:
            # Handle @username format
            username = channel_url.split('@')[1].split('/')[0]
            return f"https://www.youtube.com/@{username}/shorts"
        elif 'youtube.com/c/' in channel_url:
            channel_name = channel_url.split('/c/')[1].split('/')[0]
            return f"https://www.youtube.com/c/{channel_name}/shorts"
        elif 'youtube.com/channel/' in channel_url:
            channel_id = channel_url.split('/channel/')[1].split('/')[0]
            return f"https://www.youtube.com/channel/{channel_id}/shorts"
        return None
    
    def _get_full_video_info(self, entry: dict) -> Optional[VideoInfo]:
        """Get full video information from entry"""
        if not entry.get('url') and not entry.get('id'):
            return None
            
        # If we only have flat extraction data, try to get full info
        video_url = entry.get('url') or f"https://www.youtube.com/watch?v={entry['id']}"
        
        try:
            ydl_opts = self._get_base_ydl_options()
            ydl_opts['extract_flat'] = False
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                full_info = ydl.extract_info(video_url, download=False)
                if full_info:
                    return self._convert_to_video_info(full_info)
        except:
            # Fallback to entry data if full extraction fails
            pass
        
        # Create VideoInfo from available entry data
        return VideoInfo(
            id=entry.get('id', 'unknown'),
            title=entry.get('title', 'Unknown Title'),
            url=video_url,
            thumbnail_url=entry.get('thumbnail'),
            duration=entry.get('duration'),
            view_count=entry.get('view_count'),
            uploader=entry.get('uploader') or entry.get('channel'),
            upload_date=entry.get('upload_date'),
            platform=self.platform_name,
            extra_info=entry
        )
    
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """Download YouTube video"""
        if not output_path:
            output_path = os.path.join(self.temp_dir, f"youtube_{video_info.id}.%(ext)s")
        
        # First check if ffmpeg is available
        try:
            import shutil
            ffmpeg_available = shutil.which('ffmpeg') is not None
        except:
            ffmpeg_available = False
        
        if ffmpeg_available:
            # Use best quality if ffmpeg is available
            ydl_opts = {
                'outtmpl': output_path,
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': False,
                'format': 'best[height<=720]/best',
            }
        else:
            # Try audio-only as fallback when ffmpeg is not available
            ydl_opts = {
                'outtmpl': output_path,
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': False,
                'format': '233/234',  # Audio-only formats
            }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_info.url])
                
                # Find the downloaded file more robustly
                base_path = output_path.replace('.%(ext)s', '')
                base_dir = os.path.dirname(base_path)
                base_name = os.path.basename(base_path)
                
                # First, try the expected extensions
                for ext in [f'.{fmt}' for fmt in self.download_criteria.format_preference] + ['.m4v', '.mp4', '.webm', '.mkv', '.m4a']:
                    potential_path = base_path + ext
                    if os.path.exists(potential_path):
                        return potential_path, None
                
                # If not found, search the directory for any file starting with our base name
                try:
                    if os.path.exists(base_dir):
                        for filename in os.listdir(base_dir):
                            if filename.startswith(base_name):
                                full_path = os.path.join(base_dir, filename)
                                if os.path.isfile(full_path):
                                    return full_path, None
                except:
                    pass
                
                return None, f"Downloaded file not found. Searched for: {base_path}.*"
                
        except Exception as e:
            error_msg = str(e)
            
            # Provide helpful error messages
            if "ffmpeg" in error_msg.lower():
                return None, ("YouTube downloads require ffmpeg for video+audio merging.\n\n"
                            "Solutions:\n"
                            "1. Install ffmpeg: https://ffmpeg.org/download.html\n"
                            "2. Add ffmpeg to your PATH\n"
                            "3. Or download audio-only files\n\n"
                            f"Original error: {error_msg}")
            elif "Requested format is not available" in error_msg:
                return None, ("YouTube format not available. This video may:\n"
                            "- Require ffmpeg for video+audio merging\n"
                            "- Be region-locked or age-restricted\n"
                            "- Have changed since fetching\n\n"
                            "Install ffmpeg to access more formats.")
            else:
                return None, f"Download failed: {error_msg}"


class TwitchExtractor(PlatformExtractor):
    """Twitch clips extractor"""
    
    def __init__(self):
        super().__init__()
        self.platform_name = "twitch"
    
    def _get_default_download_criteria(self) -> PlatformDownloadCriteria:
        """Get Twitch-specific default criteria"""
        return PlatformDownloadCriteria(
            max_duration=300,   # 5 minutes for Twitch clips
            min_duration=5,     # 5 seconds minimum
            max_file_size=100,  # 100MB
            preferred_quality="best[height<=720]",
            format_preference=['mp4', 'webm', 'mkv']
        )
    
    def detect_url_type(self, url: str) -> str:
        """Detect Twitch URL type"""
        if 'clips.twitch.tv/' in url or 'twitch.tv/clip/' in url:
            return "clip"
        elif 'twitch.tv/' in url and '/clip' not in url:
            return "channel"
        else:
            return "unknown"
    
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """Get clips from Twitch source"""
        videos = []
        url_type = self.detect_url_type(source)
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'playlistend': max_videos,
            'ignoreerrors': True,
        }
        
        try:
            if url_type == "channel":
                # For channels, construct clips URL
                channel_name = self._extract_channel_name(source)
                if channel_name:
                    clips_url = f"https://www.twitch.tv/{channel_name}/clips"
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(clips_url, download=False)
                        if info and 'entries' in info:
                            for entry in info['entries']:
                                if entry and len(videos) < max_videos:
                                    video_info = self._convert_to_video_info(entry)
                                    videos.append(video_info)
            else:
                # Single clip
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(source, download=False)
                    if info:
                        video_info = self._convert_to_video_info(info)
                        videos.append(video_info)
                        
        except Exception as e:
            print(f"Error extracting Twitch clips: {e}")
        
        return videos
    
    def _extract_channel_name(self, url: str) -> Optional[str]:
        """Extract channel name from Twitch URL"""
        match = re.search(r'twitch\.tv/([^/\?]+)', url)
        return match.group(1) if match else None
    
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """Download Twitch clip"""
        if not output_path:
            output_path = os.path.join(self.temp_dir, f"twitch_{video_info.id}.%(ext)s")
        
        ydl_opts = {
            'outtmpl': output_path,
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'format': self.download_criteria.preferred_quality,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_info.url])
                
                # Find the downloaded file
                base_path = output_path.replace('.%(ext)s', '')
                for ext in [f'.{fmt}' for fmt in self.download_criteria.format_preference]:
                    potential_path = base_path + ext
                    if os.path.exists(potential_path):
                        return potential_path, None
                
                return None, "Downloaded file not found"
                
        except Exception as e:
            return None, f"Download failed: {e}"


class TikTokExtractor(PlatformExtractor):
    """TikTok extractor (refactored from existing code)"""
    
    def __init__(self):
        super().__init__()
        self.platform_name = "tiktok"
    
    def _get_default_download_criteria(self) -> PlatformDownloadCriteria:
        """Get TikTok-specific default criteria"""
        return PlatformDownloadCriteria(
            max_duration=180,   # 3 minutes for TikTok
            min_duration=3,     # 3 seconds minimum
            max_file_size=50,   # 50MB
            preferred_quality="best",
            format_preference=['mp4', 'webm', 'mkv']
        )
    
    def detect_url_type(self, url: str) -> str:
        """Detect TikTok URL type"""
        if re.match(r'https?://(?:www\.)?tiktok\.com/@[\w.-]+/video/\d+', url):
            return "video"
        elif re.match(r'https?://(?:www\.)?tiktok\.com/@[\w.-]+', url):
            return "user"
        elif re.match(r'https?://(?:www\.)?tiktok\.com/tag/[\w.-]+', url):
            return "hashtag"
        else:
            return "unknown"
    
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """Get videos from TikTok source (using existing logic)"""
        videos = []
        url_type = self.detect_url_type(source)
        
        try:
            if url_type == "user":
                videos_data = self._get_user_videos(source, max_videos)
            elif url_type == "hashtag":
                videos_data = self._get_hashtag_videos(source, max_videos)
            elif url_type == "video":
                videos_data = self._get_single_video(source)
            else:
                return videos
            
            # Convert to VideoInfo objects
            for video_data in videos_data:
                video_info = VideoInfo(
                    id=video_data.get('id', 'unknown'),
                    title=video_data.get('title', 'TikTok Video'),
                    url=video_data.get('url', source),
                    duration=video_data.get('duration', 30),
                    uploader=video_data.get('uploader', 'TikTok User'),
                    platform=self.platform_name,
                    extra_info=video_data
                )
                videos.append(video_info)
                
        except Exception as e:
            print(f"Error extracting TikTok videos: {e}")
        
        return videos
    
    def _get_user_videos(self, user_url: str, max_videos: int) -> List[dict]:
        """Get videos from TikTok user (using existing logic from video_processor.py)"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'playlistend': max_videos,
            'ignoreerrors': True,
        }
        
        videos = []
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(user_url, download=False)
                if 'entries' in info and info['entries']:
                    for entry in info['entries']:
                        if entry and isinstance(entry, dict) and 'id' in entry:
                            video_id = entry['id']
                            title = entry.get('title', 'TikTok Video')
                            duration = entry.get('duration', 30)
                            uploader = entry.get('uploader', 'TikTok User')
                            
                            if video_id:
                                video_url = entry.get('url', f"https://www.tiktok.com/@{uploader}/video/{video_id}")
                                videos.append({
                                    'id': video_id,
                                    'title': title,
                                    'url': video_url,
                                    'duration': duration,
                                    'uploader': uploader
                                })
        except Exception as e:
            print(f"Error fetching TikTok user videos: {e}")
        
        return videos
    
    def _get_hashtag_videos(self, hashtag_url: str, max_videos: int) -> List[dict]:
        """Get videos from TikTok hashtag (simplified version)"""
        # This would use the existing hashtag extraction logic
        # For now, return empty list as TikTok hashtags are problematic
        print("TikTok hashtag extraction is limited due to anti-bot measures")
        return []
    
    def _get_single_video(self, video_url: str) -> List[dict]:
        """Get single TikTok video"""
        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
                info = ydl.extract_info(video_url, download=False)
                if info:
                    return [{
                        'id': info.get('id', 'unknown'),
                        'title': info.get('title', 'TikTok Video'),
                        'url': video_url,
                        'duration': info.get('duration', 30),
                        'uploader': info.get('uploader', 'TikTok User')
                    }]
        except Exception as e:
            print(f"Error fetching single TikTok video: {e}")
        
        return []
    
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """Download TikTok video"""
        if not output_path:
            output_path = os.path.join(self.temp_dir, f"tiktok_{video_info.id}.%(ext)s")
        
        ydl_opts = {
            'outtmpl': output_path,
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'extract_flat': False,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_info.url, download=False)
                if not info:
                    return None, "Failed to extract video info"
                
                # Check duration limit using platform criteria
                duration = info.get('duration', 0)
                if duration and self.download_criteria.max_duration and duration > self.download_criteria.max_duration:
                    return None, f"Video too long ({duration}s > {self.download_criteria.max_duration}s)"
                
                # Download the video
                ydl.download([video_info.url])
                
                # Find downloaded file
                base_path = output_path.replace('.%(ext)s', '')
                for ext in [f'.{fmt}' for fmt in self.download_criteria.format_preference] + ['.m4v']:
                    potential_path = base_path + ext
                    if os.path.exists(potential_path):
                        return potential_path, None
                
                return None, "Downloaded file not found"
                
        except Exception as e:
            return None, f"Download failed: {e}"


def get_platform_extractor(url: str) -> Optional[PlatformExtractor]:
    """Factory function to get appropriate extractor for a URL"""
    if 'youtube.com' in url or 'youtu.be' in url:
        return YouTubeExtractor()
    elif 'twitch.tv' in url or 'clips.twitch.tv' in url:
        return TwitchExtractor()
    elif 'tiktok.com' in url:
        return TikTokExtractor()
    else:
        return None