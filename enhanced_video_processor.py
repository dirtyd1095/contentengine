import os
import tempfile
from typing import List, Optional, Dict, Any
from platform_extractors import get_platform_extractor, VideoInfo, PlatformExtractor, PlatformDownloadCriteria


class EnhancedVideoProcessor:
    """Enhanced video processor supporting multiple platforms"""
    
    def __init__(self):
        self.temp_dir = tempfile.mkdtemp()
        self.extractors = {}  # Cache extractors
    
    def get_extractor(self, url: str) -> Optional[PlatformExtractor]:
        """Get or create platform extractor for URL"""
        # Determine platform from URL
        platform = self._detect_platform(url)
        
        # Return cached extractor or create new one
        if platform not in self.extractors:
            self.extractors[platform] = get_platform_extractor(url)
            
            # Apply any pending criteria
            if hasattr(self, '_pending_criteria') and platform in self._pending_criteria:
                if self.extractors[platform]:
                    self.extractors[platform].set_download_criteria(self._pending_criteria[platform])
                    del self._pending_criteria[platform]
        
        return self.extractors[platform]
    
    def _detect_platform(self, url: str) -> str:
        """Detect platform from URL"""
        if 'youtube.com' in url or 'youtu.be' in url:
            return 'youtube'
        elif 'twitch.tv' in url or 'clips.twitch.tv' in url:
            return 'twitch'
        elif 'tiktok.com' in url:
            return 'tiktok'
        else:
            return 'unknown'
    
    def detect_url_type(self, url: str) -> tuple[str, str]:
        """
        Detect platform and URL type
        
        Returns:
            Tuple of (platform, url_type)
        """
        extractor = self.get_extractor(url)
        if extractor:
            platform = extractor.platform_name
            url_type = extractor.detect_url_type(url)
            return platform, url_type
        return "unknown", "unknown"
    
    def get_videos_from_source(self, source_url: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """
        Get video information from any supported platform source
        
        Args:
            source_url: URL of the source (channel, playlist, hashtag, etc.)
            max_videos: Maximum number of videos to return
            **kwargs: Platform-specific parameters
            
        Returns:
            List of VideoInfo objects
        """
        extractor = self.get_extractor(source_url)
        if not extractor:
            raise ValueError(f"Unsupported platform or invalid URL: {source_url}")
        
        # Remove max_videos from kwargs if it exists to avoid conflict
        kwargs.pop('max_videos', None)
        
        return extractor.get_videos(source_url, max_videos, **kwargs)
    
    def get_video_metadata(self, url: str) -> Optional[VideoInfo]:
        """Get metadata for a single video"""
        extractor = self.get_extractor(url)
        if not extractor:
            return None
        
        return extractor.get_video_metadata(url)
    
    def download_video(self, video_info: VideoInfo, output_dir: str = None) -> tuple[Optional[str], Optional[str]]:
        """
        Download a video using the appropriate platform extractor
        
        Args:
            video_info: VideoInfo object
            output_dir: Directory to save the video (optional)
            
        Returns:
            Tuple of (file_path, error_message)
        """
        # Get the appropriate extractor
        extractor = None
        for platform_extractor in self.extractors.values():
            if platform_extractor.platform_name == video_info.platform:
                extractor = platform_extractor
                break
        
        if not extractor:
            extractor = get_platform_extractor(video_info.url)
            if not extractor:
                return None, f"No extractor available for platform: {video_info.platform}"
        
        # Set up output path
        if output_dir:
            safe_title = self._create_safe_filename(video_info.title, video_info.id)
            output_path = os.path.join(output_dir, f"{video_info.platform}_{safe_title}.%(ext)s")
        else:
            output_path = None
        
        return extractor.download_video(video_info, output_path)
    
    def batch_download(self, videos: List[VideoInfo], output_dir: str, progress_callback=None) -> List[Dict[str, Any]]:
        """
        Download multiple videos with progress tracking
        
        Args:
            videos: List of VideoInfo objects to download
            output_dir: Directory to save videos
            progress_callback: Optional callback function for progress updates
            
        Returns:
            List of download results with status information
        """
        os.makedirs(output_dir, exist_ok=True)
        results = []
        
        for i, video_info in enumerate(videos):
            if progress_callback:
                progress_callback(i, len(videos), f"Downloading {video_info.title[:30]}...")
            
            file_path, error = self.download_video(video_info, output_dir)
            
            result = {
                'video_info': video_info,
                'success': file_path is not None,
                'file_path': file_path,
                'error': error,
                'index': i
            }
            results.append(result)
            
            if progress_callback:
                status = "✅ Success" if file_path else f"❌ Failed: {error}"
                progress_callback(i + 1, len(videos), f"{video_info.title[:30]} - {status}")
        
        return results
    
    def filter_videos(self, videos: List[VideoInfo], filters: Dict[str, Any]) -> List[VideoInfo]:
        """
        Filter videos based on criteria
        
        Args:
            videos: List of VideoInfo objects
            filters: Dictionary of filter criteria
                - min_duration: Minimum duration in seconds
                - max_duration: Maximum duration in seconds
                - min_views: Minimum view count
                - keywords: List of keywords to search in title
                - exclude_keywords: List of keywords to exclude
                - uploader: Specific uploader name
                
        Returns:
            Filtered list of VideoInfo objects
        """
        filtered_videos = videos.copy()
        
        # Duration filters
        if 'min_duration' in filters and filters['min_duration']:
            filtered_videos = [v for v in filtered_videos 
                             if v.duration and v.duration >= filters['min_duration']]
        
        if 'max_duration' in filters and filters['max_duration']:
            filtered_videos = [v for v in filtered_videos 
                             if v.duration and v.duration <= filters['max_duration']]
        
        # View count filter
        if 'min_views' in filters and filters['min_views']:
            filtered_videos = [v for v in filtered_videos 
                             if v.view_count and v.view_count >= filters['min_views']]
        
        # Keyword filters
        if 'keywords' in filters and filters['keywords']:
            keywords = [kw.lower() for kw in filters['keywords']]
            filtered_videos = [v for v in filtered_videos 
                             if any(kw in v.title.lower() for kw in keywords)]
        
        if 'exclude_keywords' in filters and filters['exclude_keywords']:
            exclude_keywords = [kw.lower() for kw in filters['exclude_keywords']]
            filtered_videos = [v for v in filtered_videos 
                             if not any(kw in v.title.lower() for kw in exclude_keywords)]
        
        # Uploader filter
        if 'uploader' in filters and filters['uploader']:
            uploader = filters['uploader'].lower()
            filtered_videos = [v for v in filtered_videos 
                             if v.uploader and uploader in v.uploader.lower()]
        
        return filtered_videos
    
    def get_platform_capabilities(self, platform: str) -> Dict[str, Any]:
        """Get capabilities and supported features for a platform"""
        capabilities = {
            'youtube': {
                'name': 'YouTube',
                'supports_shorts': True,
                'supports_channels': True,
                'supports_playlists': True,
                'supports_trending': False,  # API deprecated
                'url_patterns': ['youtube.com', 'youtu.be'],
                'description': 'YouTube videos and Shorts'
            },
            'twitch': {
                'name': 'Twitch',
                'supports_clips': True,
                'supports_channels': True,
                'supports_games': True,
                'supports_trending': True,
                'url_patterns': ['twitch.tv', 'clips.twitch.tv'],
                'description': 'Twitch clips and VODs'
            },
            'tiktok': {
                'name': 'TikTok',
                'supports_users': True,
                'supports_hashtags': True,  # Limited
                'supports_trending': False,
                'url_patterns': ['tiktok.com'],
                'description': 'TikTok videos (limited due to restrictions)',
                'warning': 'TikTok has strict anti-bot measures'
            }
        }
        
        capabilities_info = capabilities.get(platform, {})
        
        # Add current criteria info if extractor exists
        if platform in self.extractors and self.extractors[platform]:
            criteria = self.extractors[platform].get_download_criteria()
            capabilities_info['current_criteria'] = {
                'max_duration': criteria.max_duration,
                'min_duration': criteria.min_duration,
                'max_file_size': criteria.max_file_size,
                'preferred_quality': criteria.preferred_quality,
                'format_preference': criteria.format_preference
            }
        
        return capabilities_info
    
    def get_supported_platforms(self) -> List[str]:
        """Get list of supported platform names"""
        return ['youtube', 'twitch', 'tiktok']
    
    def set_platform_criteria(self, platform: str, criteria: PlatformDownloadCriteria):
        """Set download criteria for a specific platform"""
        if platform in self.extractors and self.extractors[platform]:
            self.extractors[platform].set_download_criteria(criteria)
        else:
            # Store criteria for when extractor is created
            if not hasattr(self, '_pending_criteria'):
                self._pending_criteria = {}
            self._pending_criteria[platform] = criteria
    
    def get_platform_criteria(self, platform: str) -> Optional[PlatformDownloadCriteria]:
        """Get download criteria for a specific platform"""
        if platform in self.extractors and self.extractors[platform]:
            return self.extractors[platform].get_download_criteria()
        elif hasattr(self, '_pending_criteria') and platform in self._pending_criteria:
            return self._pending_criteria[platform]
        return None
    
    def _create_safe_filename(self, title: str, video_id: str) -> str:
        """Create a safe filename from video title"""
        # Clean title for filename
        safe_title = title[:50].encode('ascii', 'ignore').decode('ascii')
        safe_title = ''.join(c for c in safe_title if c.isalnum() or c in ' -_')
        safe_title = safe_title.replace(' ', '_').strip('_')
        
        if not safe_title:
            safe_title = f"video_{video_id[:8]}"
        
        return safe_title
    
    def cleanup(self):
        """Clean up temporary files and extractors"""
        try:
            import shutil
            shutil.rmtree(self.temp_dir)
        except:
            pass
        
        # Clean up extractors
        for extractor in self.extractors.values():
            if extractor:
                extractor.cleanup()
        self.extractors.clear()


class VideoDownloadQueue:
    """Manage a queue of videos to download"""
    
    def __init__(self):
        self.queue: List[VideoInfo] = []
        self.completed: List[Dict[str, Any]] = []
        self.failed: List[Dict[str, Any]] = []
    
    def add_video(self, video_info: VideoInfo):
        """Add video to download queue"""
        self.queue.append(video_info)
    
    def add_videos(self, videos: List[VideoInfo]):
        """Add multiple videos to queue"""
        self.queue.extend(videos)
    
    def remove_video(self, video_info: VideoInfo):
        """Remove video from queue"""
        if video_info in self.queue:
            self.queue.remove(video_info)
    
    def clear_queue(self):
        """Clear all videos from queue"""
        self.queue.clear()
    
    def get_queue_size(self) -> int:
        """Get number of videos in queue"""
        return len(self.queue)
    
    def get_next_video(self) -> Optional[VideoInfo]:
        """Get next video from queue"""
        return self.queue.pop(0) if self.queue else None
    
    def mark_completed(self, video_info: VideoInfo, file_path: str):
        """Mark video as completed"""
        self.completed.append({
            'video_info': video_info,
            'file_path': file_path,
            'timestamp': os.path.getctime(file_path) if os.path.exists(file_path) else None
        })
    
    def mark_failed(self, video_info: VideoInfo, error: str):
        """Mark video as failed"""
        self.failed.append({
            'video_info': video_info,
            'error': error
        })
    
    def get_statistics(self) -> Dict[str, int]:
        """Get download statistics"""
        return {
            'queued': len(self.queue),
            'completed': len(self.completed),
            'failed': len(self.failed),
            'total_processed': len(self.completed) + len(self.failed)
        }