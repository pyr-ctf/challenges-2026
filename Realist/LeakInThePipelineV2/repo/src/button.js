// Bouton Isard : ajoute l'effet "ripple" au clic.
export function ripple(el) {
  el.addEventListener('click', () => el.classList.add('isard-btn--pressed'));
}
