(function () {
  function renderPlotlyFigure(containerId, figureJson, emptyMessage) {
    const el = document.getElementById(containerId);
    if (!el) return;

    const hasTraces =
      figureJson && Array.isArray(figureJson.data) && figureJson.data.length > 0;

    if (!hasTraces) {
      el.innerHTML = `<div class="empty-state">${escapeText(emptyMessage || "No chart series available for the selected filters.")}</div>`;
      return;
    }

    if (typeof window.Plotly === "undefined") {
      el.innerHTML = `<div class="empty-state">Plotly visualization library is loading or unavailable offline. Tabular metrics remain active below.</div>`;
      return;
    }

    el.innerHTML = "";
    const layout = Object.assign({}, figureJson.layout || {}, {
      autosize: true,
    });
    const config = {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
    };
    window.Plotly.newPlot(el, figureJson.data, layout, config);
  }

  function escapeText(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  window.FPI_CHARTS = { renderPlotlyFigure };
})();
