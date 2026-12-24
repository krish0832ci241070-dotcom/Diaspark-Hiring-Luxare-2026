import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

const currentUrl = new URL(window.location.href);
if (currentUrl.hostname === '127.0.0.1' && currentUrl.port === '5173') {
  currentUrl.hostname = 'localhost';
  window.location.replace(currentUrl.toString());
} else {
  ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}
