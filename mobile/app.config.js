// app.json holds the app's settings. This file only adds the web base path when one is given:
// `npm run build:web` builds the web version for /app on the API's server (an iPhone opens it in
// Safari and adds it to the home screen), and Expo needs to know that folder.
module.exports = ({ config }) =>
  process.env.EXPO_WEB_BASE_URL
    ? { ...config, experiments: { ...config.experiments, baseUrl: process.env.EXPO_WEB_BASE_URL } }
    : config;
