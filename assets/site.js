// Assembles e-mail addresses so they are not written in plain text in the HTML.
(function () {
  var links = document.querySelectorAll('a.email[data-u][data-d]');
  for (var i = 0; i < links.length; i++) {
    var a = links[i];
    var addr = a.getAttribute('data-u') + '@' + a.getAttribute('data-d');
    a.setAttribute('href', 'mailto:' + addr);
    a.textContent = addr;
  }
})();
