(() => {
  const name = new URLSearchParams(location.search).get('image');
  const image = document.getElementById('image');
  const error = document.getElementById('error');
  if (!name || !/^[\w.-]+\.(png|jpe?g|gif|webp)$/i.test(name)) {
    error.hidden = false;
    return;
  }
  image.addEventListener('error', () => { image.hidden = true; error.hidden = false; });
  image.src = `images/${encodeURIComponent(name)}`;
  image.hidden = false;
})();
