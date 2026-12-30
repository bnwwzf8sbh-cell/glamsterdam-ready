(function () {
  var id = new URLSearchParams(location.search).get("package");
  var sel = document.querySelector('select[name="package"]');
  if (id && sel) { var o = sel.querySelector('option[data-id="' + id.replace(/[^a-z]/g, "") + '"]'); if (o) sel.value = o.value; }
  var back = document.getElementById("backLink");
  if (back && document.referrer && document.referrer.indexOf(location.origin) === 0 && history.length > 1) {
    back.addEventListener("click", function (e) { e.preventDefault(); history.back(); });
  }
})();
