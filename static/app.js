(() => {
  const params = new URLSearchParams(location.search);
  for (const [param, property] of [['background', '--background'], ['text', '--text'], ['accent', '--accent']]) {
    const value = params.get(param);
    if (value && /^[0-9a-f]{6}$/i.test(value)) document.documentElement.style.setProperty(property, `#${value}`);
  }
  const category = document.getElementById('category');
  const factArea = document.getElementById('fact-area');
  const factText = document.getElementById('fact');
  const detail = document.getElementById('detail');
  const imageButton = document.getElementById('image-button');
  const factImage = document.getElementById('fact-image');
  const feedback = document.getElementById('feedback');
  let currentFact = null;
  let requestId = 0;

  const feedbackUrl = params.get('feedback');
  const showCategories = params.get('categories')?.toLowerCase() !== 'no';
  const imageonly = params.get('imageonly')?.toLowerCase() === 'true' ? 'true' : 'false';
  document.getElementById('category-controls').hidden = !showCategories;
  if (feedbackUrl && /^(https?:\/\/|mailto:)/i.test(feedbackUrl)) {
    feedback.href = feedbackUrl;
    feedback.hidden = false;
  }
  function renderError(message) {
    factArea.setAttribute('aria-busy', 'false');
    factText.textContent = message;
    detail.hidden = true;
    imageButton.hidden = true;
  }
  async function loadFact() {
    const token = ++requestId;
    factArea.setAttribute('aria-busy', 'true');
    factText.textContent = 'Loading a fact…';
    detail.hidden = true;
    imageButton.hidden = true;
    imageButton.removeAttribute('href');
    const query = new URLSearchParams();
    if (showCategories && category.value) query.set('category', category.value);
    if (imageonly === 'true') query.set('imageonly', imageonly);
    if (currentFact?.id) {
      query.set('previous', currentFact.id);
      query.set('previous_category', currentFact.category);
    }
    try {
      const response = await fetch(`api/fact?${query}`, { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Unable to load a fact.');
      if (token !== requestId) return;
      currentFact = data;
      factText.textContent = data.fact;
      detail.textContent = data.detail;
      if (data.ref) {
        const link = document.createElement('a');
        link.href = data.ref.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.className = 'reference';
        link.textContent = data.ref.title || '[learn more]';
        if (data.detail) detail.append(' ');
        detail.append(link);
      }
      detail.hidden = !data.detail && !data.ref;
      if (data.image) {
        factImage.src = `images/${encodeURIComponent(data.image)}`;
        imageButton.href = factImage.src;
        factImage.alt = `Illustration for: ${data.fact}`;
        imageButton.hidden = false;
      } else {
        factImage.removeAttribute('src');
        factImage.alt = '';
        imageButton.hidden = true;
      }
      factArea.setAttribute('aria-busy', 'false');
    } catch (error) {
      if (token === requestId) renderError(error.message || 'Unable to load a fact.');
    }
  }
  async function setup() {
    try {
      if (showCategories) {
        const response = await fetch(`api/categories?imageonly=${imageonly}`, { cache: 'no-store' });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Unable to load categories.');
        if (!data.categories.length) throw new Error('No matching facts are available.');
        data.categories.forEach(name => category.add(new Option(name, name)));
        const requested = params.get('category');
        category.value = data.categories.includes(requested) ? requested : data.categories[Math.floor(Math.random() * data.categories.length)];
      }
      await loadFact();
    } catch (error) { renderError(error.message || 'Unable to load this widget.'); }
  }
  category.addEventListener('change', () => { currentFact = null; loadFact(); });
  document.getElementById('refresh').addEventListener('click', event => { event.preventDefault(); loadFact(); });
  imageButton.addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const popupUrl = new URL('image-view', location.href);
    popupUrl.searchParams.set('image', currentFact.image);
    // Leave space for viewer padding and window chrome; never enlarge the image.
    const maxWidth = Math.min(1000, Math.max(1, Math.floor((screen.availWidth || 2000) / 2)));
    const maxHeight = Math.min(800, Math.max(1, Math.floor((screen.availHeight || 1600) / 2)));
    const naturalWidth = factImage.naturalWidth || 800;
    const naturalHeight = factImage.naturalHeight || 600;
    const scale = Math.min(1, Math.max(1, maxWidth - 32) / naturalWidth,
                           Math.max(1, maxHeight - 32) / naturalHeight);
    const width = Math.min(maxWidth, Math.max(200, Math.ceil(naturalWidth * scale) + 32));
    const height = Math.min(maxHeight, Math.max(200, Math.ceil(naturalHeight * scale) + 32));
    const popup = window.open(popupUrl.href, '_blank', `popup,width=${width},height=${height}`);
    if (popup) {
      popup.opener = null;
      event.preventDefault();
    }
  });
  setup();
})();
