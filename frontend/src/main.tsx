import React from 'react';
import ReactDOM from 'react-dom/client';

import './styles/index.css';

const root = ReactDOM.createRoot(document.getElementById('root') as HTMLElement);
const technicalPortal = window.location.hostname === 'superadmin.garrisons.lk';

if (technicalPortal) {
  root.render(<p role="status">Loading support portal…</p>);
  void import('./pages/admin/SupportLoginPage')
    .then(({ SupportLoginPage }) => {
      root.render(
        <React.StrictMode>
          <SupportLoginPage />
        </React.StrictMode>
      );
    })
    .catch(() => {
      root.render(<p role="alert">The support portal could not be loaded. Reload to try again.</p>);
    });
} else {
  root.render(<p role="status">Loading portal…</p>);
  void import('./BusinessPortal')
    .then(({ BusinessPortal }) => {
      root.render(
        <React.StrictMode>
          <BusinessPortal />
        </React.StrictMode>
      );
    })
    .catch(() => {
      root.render(<p role="alert">The portal could not be loaded. Reload to try again.</p>);
    });
}
