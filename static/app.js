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
  const imageContainer = document.getElementById('image-container');
  const openImage = document.getElementById('open-image');
  const factImage = document.getElementById('fact-image');
  const feedback = document.getElementById('feedback');
  let currentFact = null;
  let requestId = 0;

  const feedbackUrl = params.get('feedback');
  const imageonly = params.get('imageonly')?.toLowerCase() === 'true' ? 'true' : 'false';
  if (feedbackUrl && /^(https?:\/\/|mailto:)/i.test(feedbackUrl)) {
    feedback.href = feedbackUrl;
    feedback.hidden = false;
  }
  function renderError(message) {
    factArea.setAttribute('aria-busy', 'false');
    factText.textContent = message;
    detail.hidden = true;
    imageButton.hidden = true;
    imageContainer.hidden = true;
    openImage.hidden = true;
  }
  async function loadFact() {
    const token = ++requestId;
    factArea.setAttribute('aria-busy', 'true');
    factText.textContent = 'Loading a fact…';
    detail.hidden = true;
    imageButton.hidden = true;
    imageContainer.hidden = true;
    openImage.hidden = true;
    openImage.removeAttribute('href');
    imageButton.classList.remove('image-expanded');
    imageButton.setAttribute('aria-expanded', 'false');
    const query = new URLSearchParams();
    if (category.value) query.set('category', category.value);
    if (imageonly === 'true') query.set('imageonly', imageonly);
    if (currentFact?.id) query.set('previous', currentFact.id);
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
        openImage.href = factImage.src;
        factImage.alt = `Illustration for: ${data.fact}`;
        imageButton.hidden = false;
        imageContainer.hidden = false;
        imageButton.setAttribute('aria-label', 'Expand fact image');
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
      const response = await fetch('api/categories', { cache: 'no-store' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Unable to load categories.');
      data.categories.forEach(name => category.add(new Option(name, name)));
      const requested = params.get('category');
      if (requested && [...category.options].some(option => option.value === requested)) category.value = requested;
      await loadFact();
    } catch (error) { renderError(error.message || 'Unable to load this widget.'); }
  }
  category.addEventListener('change', () => { currentFact = null; loadFact(); });
  document.getElementById('refresh').addEventListener('click', event => { event.preventDefault(); loadFact(); });
  imageButton.addEventListener('click', () => {
    const expanded = imageButton.classList.toggle('image-expanded');
    imageButton.setAttribute('aria-expanded', String(expanded));
    imageButton.setAttribute('aria-label', expanded ? 'Collapse fact image' : 'Expand fact image');
    openImage.hidden = !expanded;
  });
  setup();
})();
