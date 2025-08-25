import yt_dlp
import requests
import re
from typing import List, Dict, Any, Optional
from platform_extractors import PlatformExtractor, VideoInfo
from dataclasses import dataclass


@dataclass
class SearchCriteria:
    """Search criteria for video discovery"""
    keywords: List[str] = None
    category: str = None
    duration_min: int = None  # seconds
    duration_max: int = None  # seconds
    view_count_min: int = None
    upload_date_after: str = None  # YYYY-MM-DD
    max_results: int = 50
    sort_by: str = "relevance"  # relevance, views, date, duration
    
    def __post_init__(self):
        if self.keywords is None:
            self.keywords = []


class SearchEnhancedYouTubeExtractor(PlatformExtractor):
    """Enhanced YouTube extractor with search capabilities"""
    
    def __init__(self):
        super().__init__()
        self.platform_name = "youtube"
    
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
    
    def search_videos(self, criteria: SearchCriteria) -> List[VideoInfo]:
        """Search YouTube for videos based on criteria"""
        videos = []
        
        # Build search query
        search_query = self._build_youtube_search_query(criteria)
        if not search_query:
            return videos
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'playlistend': criteria.max_results,
            'ignoreerrors': True,
        }
        
        # Add date filter if specified
        if criteria.upload_date_after:
            ydl_opts['dateafter'] = criteria.upload_date_after.replace('-', '')
        
        try:
            search_url = f"ytsearch{criteria.max_results}:{search_query}"
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_url, download=False)
                
                if info and 'entries' in info:
                    for entry in info['entries']:
                        if entry and len(videos) < criteria.max_results:
                            video_info = self._process_youtube_entry(entry, criteria)
                            if video_info:
                                videos.append(video_info)
        
        except Exception as e:
            print(f"YouTube search error: {e}")
        
        return self._filter_and_sort_videos(videos, criteria)
    
    def _build_youtube_search_query(self, criteria: SearchCriteria) -> str:
        """Build YouTube search query from criteria"""
        query_parts = []
        
        # Add keywords
        if criteria.keywords:
            query_parts.extend(criteria.keywords)
        
        # Add category-specific terms
        if criteria.category:
            category_terms = {
                'gaming': ['gaming', 'gameplay', 'game'],
                'music': ['music', 'song', 'audio'],
                'comedy': ['funny', 'comedy', 'humor'],
                'education': ['tutorial', 'learn', 'education'],
                'tech': ['technology', 'tech', 'review'],
                'lifestyle': ['lifestyle', 'vlog', 'daily'],
                'sports': ['sports', 'fitness', 'workout'],
                'news': ['news', 'current events', 'breaking']
            }
            if criteria.category.lower() in category_terms:
                query_parts.extend(category_terms[criteria.category.lower()])
        
        # For shorts, add duration filter
        if criteria.duration_max and criteria.duration_max <= 60:
            query_parts.append('shorts')
        
        return ' '.join(query_parts)
    
    def _process_youtube_entry(self, entry: dict, criteria: SearchCriteria) -> Optional[VideoInfo]:
        """Process YouTube entry into VideoInfo"""
        try:
            # Filter by duration if specified
            duration = entry.get('duration', 0)
            if criteria.duration_min and duration < criteria.duration_min:
                return None
            if criteria.duration_max and duration > criteria.duration_max:
                return None
            
            # Filter by view count if specified
            view_count = entry.get('view_count', 0)
            if criteria.view_count_min and view_count < criteria.view_count_min:
                return None
            
            video_url = entry.get('url') or f"https://www.youtube.com/watch?v={entry['id']}"
            
            return VideoInfo(
                id=entry.get('id', 'unknown'),
                title=entry.get('title', 'Unknown Title'),
                url=video_url,
                thumbnail_url=entry.get('thumbnail'),
                duration=duration,
                view_count=view_count,
                uploader=entry.get('uploader') or entry.get('channel'),
                upload_date=entry.get('upload_date'),
                description=entry.get('description'),
                platform=self.platform_name,
                extra_info=entry
            )
        except:
            return None
    
    def get_trending_videos(self, category: str = None, max_results: int = 50) -> List[VideoInfo]:
        """Get trending YouTube videos (limited due to API changes)"""
        # YouTube deprecated trending API, so we'll search for popular recent content
        criteria = SearchCriteria(
            keywords=['trending', 'popular', 'viral'] if not category else [category, 'trending'],
            max_results=max_results,
            sort_by='views'
        )
        return self.search_videos(criteria)
    
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """Get videos from YouTube source (existing method)"""
        return super().get_videos(source, max_videos, **kwargs)
    
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """Download YouTube video (existing method)"""
        return super().download_video(video_info, output_path)
    
    def _filter_and_sort_videos(self, videos: List[VideoInfo], criteria: SearchCriteria) -> List[VideoInfo]:
        """Filter and sort videos based on criteria"""
        # Sort videos
        if criteria.sort_by == 'views':
            videos.sort(key=lambda x: x.view_count or 0, reverse=True)
        elif criteria.sort_by == 'date':
            videos.sort(key=lambda x: x.upload_date or '0', reverse=True)
        elif criteria.sort_by == 'duration':
            videos.sort(key=lambda x: x.duration or 0, reverse=True)
        # 'relevance' is default from search results
        
        return videos[:criteria.max_results]


class SearchEnhancedTwitchExtractor(PlatformExtractor):
    """Enhanced Twitch extractor with search capabilities"""
    
    def __init__(self):
        super().__init__()
        self.platform_name = "twitch"
    
    def detect_url_type(self, url: str) -> str:
        """Detect Twitch URL type"""
        if 'clips.twitch.tv/' in url or 'twitch.tv/clip/' in url:
            return "clip"
        elif 'twitch.tv/' in url and '/clip' not in url:
            return "channel"
        else:
            return "unknown"
    
    def search_videos(self, criteria: SearchCriteria) -> List[VideoInfo]:
        """Search Twitch for clips based on criteria"""
        videos = []
        
        # Twitch search is limited, so we'll use popular games/categories
        search_terms = self._build_twitch_search_terms(criteria)
        
        try:
            for search_term in search_terms:
                # Search for clips using yt-dlp's Twitch support
                search_results = self._search_twitch_clips(search_term, criteria.max_results // len(search_terms))
                videos.extend(search_results)
                
                if len(videos) >= criteria.max_results:
                    break
        
        except Exception as e:
            print(f"Twitch search error: {e}")
        
        return self._filter_and_sort_videos(videos, criteria)
    
    def _build_twitch_search_terms(self, criteria: SearchCriteria) -> List[str]:
        """Build Twitch search terms from criteria"""
        terms = []
        
        # Add keywords as potential game/category names
        if criteria.keywords:
            terms.extend(criteria.keywords)
        
        # Add popular games for categories
        if criteria.category:
            category_games = {
                'gaming': ['Just Chatting', 'League of Legends', 'Fortnite', 'Minecraft', 'Valorant'],
                'music': ['Music & Performing Arts', 'Just Chatting'],
                'comedy': ['Just Chatting', 'Talk Shows & Podcasts'],
                'education': ['Science & Technology', 'Just Chatting'],
                'tech': ['Science & Technology', 'Software and Game Development'],
                'lifestyle': ['Just Chatting', 'Talk Shows & Podcasts'],
                'sports': ['Sports', 'FIFA', 'NBA 2K'],
                'news': ['Just Chatting', 'Talk Shows & Podcasts']
            }
            if criteria.category.lower() in category_games:
                terms.extend(category_games[criteria.category.lower()])
        
        # Default popular categories if no specific terms
        if not terms:
            terms = ['Just Chatting', 'League of Legends', 'Fortnite', 'Minecraft']
        
        return terms[:5]  # Limit to avoid too many requests
    
    def _search_twitch_clips(self, search_term: str, max_results: int) -> List[VideoInfo]:
        """Search for clips using popular streamers and channels"""
        videos = []
        
        # Get popular streamers based on search term/category
        streamers = self._get_relevant_streamers(search_term)
        
        clips_per_streamer = max(1, max_results // len(streamers))
        
        for streamer in streamers[:5]:  # Limit to 5 streamers to avoid too many requests
            try:
                # Get clips from this streamer
                streamer_url = f"https://www.twitch.tv/{streamer}/clips"
                
                ydl_opts = {
                    'quiet': True,
                    'no_warnings': True,
                    'extract_flat': True,
                    'playlistend': clips_per_streamer,
                    'ignoreerrors': True,
                }
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(streamer_url, download=False)
                    if info and 'entries' in info:
                        for entry in info['entries'][:clips_per_streamer]:
                            if entry:
                                video_info = self._convert_twitch_entry(entry)
                                if video_info:
                                    videos.append(video_info)
                
                if len(videos) >= max_results:
                    break
                    
            except Exception as e:
                print(f"Error getting clips from {streamer}: {e}")
                continue
        
        return videos
    
    def _get_relevant_streamers(self, search_term: str) -> List[str]:
        """Get relevant streamers based on search term"""
        # Gaming streamers
        gaming_streamers = ['ninja', 'shroud', 'summit1g', 'timthetatman', 'lirik', 'sodapoppin', 'xqcow']
        
        # Music streamers
        music_streamers = ['trainwreckstv', 'hasanabi', 'mizkif', 'pokimane']
        
        # General/variety streamers
        variety_streamers = ['asmongold', 'nickmercs', 'tfue', 'drdisrespect']
        
        search_lower = search_term.lower()
        
        # Return relevant streamers based on search term
        if any(word in search_lower for word in ['game', 'gaming', 'fps', 'shooter', 'fortnite', 'valorant']):
            return gaming_streamers
        elif any(word in search_lower for word in ['music', 'song', 'dance']):
            return music_streamers
        elif any(word in search_lower for word in ['funny', 'comedy', 'chat', 'reaction']):
            return variety_streamers
        else:
            # Return a mix of popular streamers
            return gaming_streamers[:3] + variety_streamers[:2]
    
    def _convert_twitch_entry(self, entry: dict) -> Optional[VideoInfo]:
        """Convert Twitch entry to VideoInfo"""
        try:
            return VideoInfo(
                id=entry.get('id', 'unknown'),
                title=entry.get('title', 'Twitch Clip'),
                url=entry.get('url', entry.get('webpage_url', '')),
                thumbnail_url=entry.get('thumbnail'),
                duration=entry.get('duration'),
                view_count=entry.get('view_count'),
                uploader=entry.get('uploader') or entry.get('creator'),
                upload_date=entry.get('upload_date'),
                description=entry.get('description'),
                platform=self.platform_name,
                extra_info=entry
            )
        except:
            return None
    
    def get_popular_clips(self, timeframe: str = '7d', max_results: int = 50) -> List[VideoInfo]:
        """Get popular Twitch clips from various streamers"""
        videos = []
        
        # Popular Twitch streamers across different categories
        popular_streamers = [
            'ninja', 'shroud', 'pokimane', 'xqcow', 'summit1g',
            'tfue', 'sodapoppin', 'lirik', 'drdisrespect', 'timthetatman'
        ]
        
        clips_per_streamer = max(1, max_results // len(popular_streamers))
        
        for streamer in popular_streamers:
            try:
                streamer_url = f"https://www.twitch.tv/{streamer}/clips"
                streamer_clips = self.get_videos(streamer_url, clips_per_streamer)
                videos.extend(streamer_clips)
                
                if len(videos) >= max_results:
                    break
                    
            except Exception as e:
                print(f"Error getting clips from {streamer}: {e}")
                continue
        
        return videos[:max_results]
    
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """Get videos from Twitch source (existing method)"""
        return super().get_videos(source, max_videos, **kwargs)
    
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """Download Twitch clip (existing method)"""
        return super().download_video(video_info, output_path)
    
    def _filter_and_sort_videos(self, videos: List[VideoInfo], criteria: SearchCriteria) -> List[VideoInfo]:
        """Filter and sort videos based on criteria"""
        # Filter by duration
        if criteria.duration_min or criteria.duration_max:
            videos = [v for v in videos if self._duration_matches(v.duration, criteria)]
        
        # Filter by view count
        if criteria.view_count_min:
            videos = [v for v in videos if v.view_count and v.view_count >= criteria.view_count_min]
        
        # Sort videos
        if criteria.sort_by == 'views':
            videos.sort(key=lambda x: x.view_count or 0, reverse=True)
        elif criteria.sort_by == 'date':
            videos.sort(key=lambda x: x.upload_date or '0', reverse=True)
        elif criteria.sort_by == 'duration':
            videos.sort(key=lambda x: x.duration or 0, reverse=True)
        
        return videos[:criteria.max_results]
    
    def _duration_matches(self, duration: Optional[int], criteria: SearchCriteria) -> bool:
        """Check if duration matches criteria"""
        if not duration:
            return True
        
        if criteria.duration_min and duration < criteria.duration_min:
            return False
        if criteria.duration_max and duration > criteria.duration_max:
            return False
        
        return True


class SearchEnhancedTikTokExtractor(PlatformExtractor):
    """Enhanced TikTok extractor with limited search capabilities"""
    
    def __init__(self):
        super().__init__()
        self.platform_name = "tiktok"
    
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
    
    def search_videos(self, criteria: SearchCriteria) -> List[VideoInfo]:
        """Limited TikTok search - uses popular users approach"""
        videos = []
        
        # Since TikTok hashtag search is very limited, try popular users instead
        popular_users = self._get_popular_users_for_category(criteria)
        
        if not popular_users:
            print("TikTok search is very limited due to anti-bot measures")
            return []
        
        videos_per_user = max(1, criteria.max_results // len(popular_users))
        
        for user in popular_users[:3]:  # Limit to 3 users to avoid blocks
            try:
                user_url = f"https://www.tiktok.com/@{user}"
                user_videos = self._get_user_videos_simple(user_url, videos_per_user)
                videos.extend(user_videos)
                
                if len(videos) >= criteria.max_results:
                    break
                    
            except Exception as e:
                print(f"TikTok user {user} search failed: {e}")
                continue
        
        return self._filter_and_sort_videos(videos, criteria)
    
    def _get_popular_users_for_category(self, criteria: SearchCriteria) -> List[str]:
        """Get popular TikTok users based on search criteria"""
        # Popular TikTok creators by category
        gaming_users = ['ninja', 'pokimane', 'lilypichu', 'valkyrae']
        comedy_users = ['zachking', 'brentrivera', 'jordanhowlett', 'spencerx']
        music_users = ['justinbieber', 'arianagrande', 'theweeknd', 'dualipa']
        general_users = ['charlidamelio', 'addisonre', 'bellapoarch', 'dixiedamelio']
        
        # Check keywords and category
        keywords = [kw.lower() for kw in (criteria.keywords or [])]
        category = criteria.category.lower() if criteria.category else ""
        
        if any(word in keywords + [category] for word in ['game', 'gaming', 'fps']):
            return gaming_users
        elif any(word in keywords + [category] for word in ['funny', 'comedy', 'joke']):
            return comedy_users
        elif any(word in keywords + [category] for word in ['music', 'song', 'dance']):
            return music_users
        else:
            return general_users
    
    def _get_user_videos_simple(self, user_url: str, max_videos: int) -> List[VideoInfo]:
        """Simple user video extraction for TikTok"""
        videos = []
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'playlistend': max_videos,
            'ignoreerrors': True,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(user_url, download=False)
                if info and 'entries' in info:
                    for entry in info['entries'][:max_videos]:
                        if entry and isinstance(entry, dict) and 'id' in entry:
                            video_info = VideoInfo(
                                id=entry.get('id', 'unknown'),
                                title=entry.get('title', 'TikTok Video'),
                                url=entry.get('url', f"https://www.tiktok.com/@user/video/{entry.get('id')}"),
                                thumbnail_url=entry.get('thumbnail'),
                                duration=entry.get('duration', 30),
                                view_count=entry.get('view_count'),
                                uploader=entry.get('uploader', 'TikTok User'),
                                upload_date=entry.get('upload_date'),
                                platform=self.platform_name,
                                extra_info=entry
                            )
                            videos.append(video_info)
        except Exception as e:
            print(f"Error getting TikTok videos from {user_url}: {e}")
        
        return videos
    
    def get_trending_hashtags(self) -> List[str]:
        """Get list of trending TikTok hashtags (limited)"""
        # Popular/common hashtags - in practice, this would use TikTok API
        return [
            'fyp', 'foryou', 'viral', 'trending', 'funny', 'comedy',
            'dance', 'music', 'tutorial', 'diy', 'food', 'travel',
            'fashion', 'beauty', 'pets', 'gaming', 'sports', 'art'
        ]
    
    def _get_hashtag_videos(self, hashtag_url: str, max_videos: int) -> List[VideoInfo]:
        """Get videos from TikTok hashtag (simplified version)"""
        # This would use the existing hashtag extraction logic from the original code
        # For now, return empty list due to TikTok restrictions
        print(f"TikTok hashtag search is limited due to anti-bot measures")
        return []
    
    def get_videos(self, source: str, max_videos: int = 50, **kwargs) -> List[VideoInfo]:
        """Get videos from TikTok source (existing method)"""
        return super().get_videos(source, max_videos, **kwargs)
    
    def download_video(self, video_info: VideoInfo, output_path: str = None) -> tuple[Optional[str], Optional[str]]:
        """Download TikTok video (existing method)"""
        return super().download_video(video_info, output_path)
    
    def _filter_and_sort_videos(self, videos: List[VideoInfo], criteria: SearchCriteria) -> List[VideoInfo]:
        """Filter and sort videos based on criteria"""
        # Basic filtering (TikTok has limited metadata)
        if criteria.duration_max and criteria.duration_max < 180:  # 3 minutes
            videos = [v for v in videos if not v.duration or v.duration <= criteria.duration_max]
        
        return videos[:criteria.max_results]


def get_search_enhanced_extractor(platform: str) -> Optional[PlatformExtractor]:
    """Factory function to get search-enhanced extractor for platform"""
    extractors = {
        'youtube': SearchEnhancedYouTubeExtractor,
        'twitch': SearchEnhancedTwitchExtractor,
        'tiktok': SearchEnhancedTikTokExtractor
    }
    
    if platform in extractors:
        return extractors[platform]()
    return None