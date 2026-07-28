import axios from 'axios';

const fallbackBaseUrls = [
  import.meta.env.VITE_API_URL || 'http://localhost:5001/api'
];

const api = axios.create({
  baseURL: fallbackBaseUrls[0]
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    console.error('API request failed:', error.message);
    return Promise.reject(error);
  }
);

export default api;