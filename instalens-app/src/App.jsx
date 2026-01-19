import { useState } from 'react';
import { Search, TrendingUp, Users, Calendar, Hash } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

// Engagement Rate Calculation Function
const calculateEngagementRate = (likes, comments, followers) => {
  if (followers === 0) return 0;
  const totalEngagement = likes + comments;
  return ((totalEngagement / followers) * 100).toFixed(2);
};

// Mock Data
const mockUserData = {
  username: 'fashionista_daily',
  followers: 125430,
  totalPosts: 342,
  avgLikesPerPost: 8450,
  avgCommentsPerPost: 234,
  postFrequency: '4.2 posts/week',
  topHashtags: [
    { tag: '#fashion', count: 156 },
    { tag: '#style', count: 142 },
    { tag: '#ootd', count: 128 },
    { tag: '#instafashion', count: 119 },
    { tag: '#fashionblogger', count: 98 },
    { tag: '#streetstyle', count: 87 },
    { tag: '#fashionista', count: 76 },
    { tag: '#styleinspo', count: 65 },
    { tag: '#trendy', count: 54 },
    { tag: '#fashiongram', count: 48 },
  ],
  likesPerPostData: [
    { post: 'Post 1', likes: 7200 },
    { post: 'Post 2', likes: 8900 },
    { post: 'Post 3', likes: 6800 },
    { post: 'Post 4', likes: 9500 },
    { post: 'Post 5', likes: 8200 },
    { post: 'Post 6', likes: 10200 },
    { post: 'Post 7', likes: 7800 },
    { post: 'Post 8', likes: 9100 },
    { post: 'Post 9', likes: 8700 },
    { post: 'Post 10', likes: 11000 },
  ],
};

function App() {
  const [username, setUsername] = useState('');
  const [showDashboard, setShowDashboard] = useState(false);
  const [userData, setUserData] = useState(null);

  const handleSearch = (e) => {
    e.preventDefault();
    if (username.trim()) {
      // Calculate engagement rate
      const engagementRate = calculateEngagementRate(
        mockUserData.avgLikesPerPost,
        mockUserData.avgCommentsPerPost,
        mockUserData.followers
      );

      setUserData({
        ...mockUserData,
        username: username,
        engagementRate,
      });
      setShowDashboard(true);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-950 via-gray-900 to-gray-950">
      {/* Hero Section */}
      {!showDashboard ? (
        <div className="flex items-center justify-center min-h-screen px-4">
          <div className="max-w-3xl w-full text-center">
            {/* Logo/Title */}
            <div className="mb-8">
              <h1 className="text-6xl font-bold mb-4 bg-gradient-to-r from-purple-400 via-pink-500 to-purple-600 bg-clip-text text-transparent">
                InstaLens
              </h1>
              <p className="text-gray-400 text-lg">
                Analyze Instagram profiles with powerful insights
              </p>
            </div>

            {/* Search Bar */}
            <form onSubmit={handleSearch} className="relative">
              <div className="relative">
                <Search className="absolute left-6 top-1/2 transform -translate-y-1/2 text-gray-500" size={24} />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter Instagram username..."
                  className="w-full px-16 py-6 text-lg bg-gray-900/50 border-2 border-gray-800 rounded-2xl focus:outline-none focus:border-purple-500 transition-all duration-300 backdrop-blur-sm placeholder-gray-600"
                />
                <button
                  type="submit"
                  className="absolute right-3 top-1/2 transform -translate-y-1/2 px-8 py-3 bg-gradient-to-r from-purple-600 to-pink-600 rounded-xl font-semibold hover:from-purple-700 hover:to-pink-700 transition-all duration-300 shadow-lg hover:shadow-purple-500/50"
                >
                  Analyze
                </button>
              </div>
            </form>

            {/* Feature Highlights */}
            <div className="mt-16 grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="p-6 bg-gray-900/30 border border-gray-800 rounded-xl backdrop-blur-sm">
                <TrendingUp className="mx-auto mb-3 text-purple-500" size={32} />
                <h3 className="font-semibold mb-2">Engagement Metrics</h3>
                <p className="text-sm text-gray-500">Real-time engagement rate calculations</p>
              </div>
              <div className="p-6 bg-gray-900/30 border border-gray-800 rounded-xl backdrop-blur-sm">
                <Hash className="mx-auto mb-3 text-pink-500" size={32} />
                <h3 className="font-semibold mb-2">Hashtag Analytics</h3>
                <p className="text-sm text-gray-500">Top performing hashtags analysis</p>
              </div>
              <div className="p-6 bg-gray-900/30 border border-gray-800 rounded-xl backdrop-blur-sm">
                <Calendar className="mx-auto mb-3 text-purple-500" size={32} />
                <h3 className="font-semibold mb-2">Post Frequency</h3>
                <p className="text-sm text-gray-500">Track posting patterns and trends</p>
              </div>
            </div>
          </div>
        </div>
      ) : (
        /* Dashboard */
        <div className="min-h-screen py-8 px-4">
          {/* Header */}
          <div className="max-w-7xl mx-auto mb-8">
            <button
              onClick={() => setShowDashboard(false)}
              className="mb-6 px-6 py-2 bg-gray-900 border border-gray-800 rounded-lg hover:bg-gray-800 transition-all duration-300 flex items-center gap-2"
            >
              <Search size={18} />
              New Search
            </button>
            <h1 className="text-4xl font-bold mb-2 bg-gradient-to-r from-purple-400 to-pink-500 bg-clip-text text-transparent">
              @{userData?.username}
            </h1>
            <p className="text-gray-500">Profile Analytics Dashboard</p>
          </div>

          <div className="max-w-7xl mx-auto space-y-8">
            {/* KPI Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Engagement Rate */}
              <div className="bg-gradient-to-br from-purple-900/40 to-purple-800/20 border border-purple-700/30 rounded-2xl p-6 backdrop-blur-sm shadow-lg">
                <div className="flex items-center justify-between mb-4">
                  <TrendingUp className="text-purple-400" size={28} />
                  <span className="text-xs font-semibold text-purple-400 bg-purple-500/20 px-3 py-1 rounded-full">
                    KEY METRIC
                  </span>
                </div>
                <h3 className="text-gray-400 text-sm mb-2">Engagement Rate</h3>
                <p className="text-4xl font-bold text-white mb-2">{userData?.engagementRate}%</p>
                <p className="text-xs text-gray-500">
                  Based on avg. {userData?.avgLikesPerPost.toLocaleString()} likes + {userData?.avgCommentsPerPost} comments
                </p>
              </div>

              {/* Follower Count */}
              <div className="bg-gradient-to-br from-pink-900/40 to-pink-800/20 border border-pink-700/30 rounded-2xl p-6 backdrop-blur-sm shadow-lg">
                <div className="flex items-center justify-between mb-4">
                  <Users className="text-pink-400" size={28} />
                  <span className="text-xs font-semibold text-pink-400 bg-pink-500/20 px-3 py-1 rounded-full">
                    AUDIENCE
                  </span>
                </div>
                <h3 className="text-gray-400 text-sm mb-2">Followers</h3>
                <p className="text-4xl font-bold text-white mb-2">
                  {userData?.followers.toLocaleString()}
                </p>
                <p className="text-xs text-gray-500">{userData?.totalPosts} total posts</p>
              </div>

              {/* Post Frequency */}
              <div className="bg-gradient-to-br from-purple-900/40 to-pink-900/40 border border-purple-700/30 rounded-2xl p-6 backdrop-blur-sm shadow-lg">
                <div className="flex items-center justify-between mb-4">
                  <Calendar className="text-purple-400" size={28} />
                  <span className="text-xs font-semibold text-purple-400 bg-purple-500/20 px-3 py-1 rounded-full">
                    ACTIVITY
                  </span>
                </div>
                <h3 className="text-gray-400 text-sm mb-2">Post Frequency</h3>
                <p className="text-4xl font-bold text-white mb-2">{userData?.postFrequency}</p>
                <p className="text-xs text-gray-500">Consistent posting schedule</p>
              </div>
            </div>

            {/* Chart Section */}
            <div className="bg-gray-900/50 border border-gray-800 rounded-2xl p-8 backdrop-blur-sm shadow-lg">
              <h3 className="text-xl font-semibold mb-6 flex items-center gap-2">
                <TrendingUp className="text-purple-500" size={24} />
                Likes Per Post (Last 10 Posts)
              </h3>
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={userData?.likesPerPostData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                    <XAxis
                      dataKey="post"
                      stroke="#9CA3AF"
                      style={{ fontSize: '12px' }}
                    />
                    <YAxis
                      stroke="#9CA3AF"
                      style={{ fontSize: '12px' }}
                      tickFormatter={(value) => `${(value / 1000).toFixed(0)}k`}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#1F2937',
                        border: '1px solid #374151',
                        borderRadius: '8px',
                        color: '#F9FAFB'
                      }}
                      formatter={(value) => [`${value.toLocaleString()} likes`, 'Likes']}
                    />
                    <Line
                      type="monotone"
                      dataKey="likes"
                      stroke="#A855F7"
                      strokeWidth={3}
                      dot={{ fill: '#EC4899', strokeWidth: 2, r: 5 }}
                      activeDot={{ r: 7, fill: '#EC4899' }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Hashtag Cloud */}
            <div className="bg-gray-900/50 border border-gray-800 rounded-2xl p-8 backdrop-blur-sm shadow-lg">
              <h3 className="text-xl font-semibold mb-6 flex items-center gap-2">
                <Hash className="text-pink-500" size={24} />
                Top Performing Hashtags
              </h3>
              <div className="flex flex-wrap gap-3">
                {userData?.topHashtags.map((hashtag, index) => {
                  const intensity = Math.floor(((hashtag.count - 48) / (156 - 48)) * 5);
                  const colors = [
                    'bg-purple-900/40 text-purple-300 border-purple-700/50',
                    'bg-purple-800/50 text-purple-200 border-purple-600/60',
                    'bg-purple-700/60 text-purple-100 border-purple-500/70',
                    'bg-purple-600/70 text-white border-purple-400/80',
                    'bg-gradient-to-r from-purple-600 to-pink-600 text-white border-pink-500',
                  ];

                  return (
                    <div
                      key={index}
                      className={`px-5 py-3 rounded-full border backdrop-blur-sm transition-all duration-300 hover:scale-110 hover:shadow-lg ${colors[intensity]}`}
                    >
                      <span className="font-semibold">{hashtag.tag}</span>
                      <span className="ml-2 text-xs opacity-75">({hashtag.count})</span>
                    </div>
                  );
                })}
              </div>
              <div className="mt-6 pt-6 border-t border-gray-800">
                <p className="text-sm text-gray-500">
                  💡 Tip: Hashtags with higher counts indicate better performance and reach
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
