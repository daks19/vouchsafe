import React from 'react';

// A page that fails to load or draw shows this inside the shell, never a blank app. After a new release the old page
// files are gone from the server, so reloading (which fetches the new ones) is what fixes it.
export default class PageError extends React.Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error) { console.error(error); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="card m-4 max-w-lg p-6 sm:m-6">
        <h1 className="serif text-2xl font-bold">This page did not load</h1>
        <p className="mt-2 text-gray-700">Vouchsafe may have been updated since this tab opened. Reloading fetches the new version; the menu above still works.</p>
        <button type="button" onClick={() => window.location.reload()}
                className="mt-4 inline-flex min-h-11 items-center rounded-lg bg-accent-800 px-5 font-semibold text-white hover:bg-accent-900">
          Reload the page
        </button>
      </div>
    );
  }
}
