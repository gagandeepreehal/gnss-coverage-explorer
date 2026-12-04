(() => {
  const container = document.querySelector('#route-map');
  const figure = container.closest('figure');
  const fallback = figure.querySelector('.coverage-map-fallback');
  const tools = figure.querySelector('.coverage-map-tools');
  const status = figure.querySelector('.coverage-map-error');
  const dataUrl = new URL('generated/density.json', document.currentScript.src);

  async function showMap() {
    let map;
    let tileTimeout;
    try {
      const response = await fetch(dataUrl, { signal: AbortSignal.timeout(10000) });
      if (!response.ok) throw new Error('Map density data unavailable');
      const cells = await response.json();
      if (!cells.length) throw new Error('No usable GNSS positions');
      const bounds = L.latLngBounds(cells.map(([lat, lng]) => [lat, lng]));
      map = L.map(container, {
        minZoom: 2,
        maxZoom: 14,
        scrollWheelZoom: false,
        zoomAnimation: false,
      });
      const fitCoverage = () => map.fitBounds(bounds, { padding: [20, 20], animate: false });
      fitCoverage();

      const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        noWrap: true,
        referrerPolicy: 'strict-origin-when-cross-origin',
      });
      const tilesReady = new Promise((resolve, reject) => {
        tiles.once('tileload', resolve);
        tiles.once('load', () => reject(new Error('No basemap tiles loaded')));
        tileTimeout = setTimeout(() => reject(new Error('Basemap tiles timed out')), 10000);
      });
      tiles.addTo(map);
      await tilesReady;

      L.heatLayer(cells.map(([lat, lng, weight]) => [lat, lng, Math.sqrt(weight)]), {
        radius: 8,
        blur: 7,
        max: 150,
        maxZoom: 13,
        minOpacity: 0.28,
        gradient: { 0.0: '#6a00a8', 0.2: '#254bff', 0.4: '#00cfff', 0.6: '#00c853', 0.8: '#ffeb00', 0.9: '#ff8c00', 1: '#e60026' },
      }).addTo(map);
      L.control.scale({ imperial: false }).addTo(map);
      tools.querySelector('button').addEventListener('click', fitCoverage);
      container.classList.add('is-ready');
      container.inert = false;
      if (fallback.contains(document.activeElement)) container.focus({ preventScroll: true });
      fallback.hidden = true;
      tools.hidden = false;
    } catch {
      map?.remove();
      status.textContent = 'Map unavailable. Check that you built the density file and that the basemap is reachable.';
    } finally {
      clearTimeout(tileTimeout);
    }
  }

  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      void showMap();
    }, { rootMargin: '200px' });
    observer.observe(container);
  } else {
    void showMap();
  }
})();
