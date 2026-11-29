(function () {
  "use strict";

  async function request(url, options) {
    var config = Object.assign({ credentials: "same-origin", headers: {} }, options || {});
    if (config.body && typeof config.body !== "string") {
      config.headers["Content-Type"] = "application/json";
      config.body = JSON.stringify(config.body);
    }
    var response = await fetch(url, config);
    var text = await response.text();
    var data = text ? JSON.parse(text) : null;
    if (!response.ok) {
      var error = new Error("request failed: " + response.status);
      error.status = response.status;
      error.payload = data;
      throw error;
    }
    return data;
  }

  function fieldErrors(error) {
    var detail = error && error.payload && error.payload.detail;
    if (detail && Array.isArray(detail.errors)) {
      return detail.errors;
    }
    return [];
  }

  function query(name) {
    return new URLSearchParams(window.location.search).get(name) || "";
  }

  function setText(el, value) {
    if (el) { el.textContent = value === null || value === undefined ? "" : String(value); }
  }

  function byTestId(id) {
    return document.querySelector("[data-testid='" + id + "']");
  }

  window.CRM = {
    request: request,
    fieldErrors: fieldErrors,
    query: query,
    setText: setText,
    byTestId: byTestId
  };
})();
