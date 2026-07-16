import axios from 'axios';

const fallbackBaseUrls = [
  import.meta.env.VITE_API_URL || 'http://localhost:5000/api',
  'http://localhost:5001/api'
];

const api = axios.create({
  baseURL: fallbackBaseUrls[0]
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const isRetry = error.config?.__isRetry;
    const shouldFallback = !isRetry && !import.meta.env.VITE_API_URL && error.code === 'ERR_NETWORK';

    if (shouldFallback) {
      const fallbackUrl = fallbackBaseUrls[1];
      api.defaults.baseURL = fallbackUrl;
      error.config.__isRetry = true;
      error.config.baseURL = fallbackUrl;
      console.warn('Backend unavailable on 5000; retrying against 5001');
      return api.request(error.config);
    }

    console.error('API request failed:', error.message);
    return Promise.reject(error);
  }
);

export default api;
