const toggle = document.querySelector('.toggle');
const menu = document.querySelector('#menu');
toggle.hidden = false;
menu.classList.add('collapsible');
function setMenu(open) {
    toggle.setAttribute('aria-expanded', String(open));
    menu.classList.toggle('open', open);
}
toggle.addEventListener('click', () => setMenu(!menu.classList.contains('open')));
document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu.classList.contains('open')) {
        setMenu(false);
        toggle.focus();
    }
});
menu.addEventListener('click', event => {
    if (event.target.closest('a')) setMenu(false);
});
document.addEventListener('submit', event => {
    const message = event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
});
