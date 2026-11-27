document.querySelector('#assessment').addEventListener('submit', function(event) {
event.preventDefault(); const value = new FormData(this).get('pathway');
const targets = {therapy: ['how-it-works.html', 'Explore video therapy'], adhd: ['adhd.html', 'Explore ADHD care'], wren: ['wren.html', 'Meet Wren']};
const result = document.querySelector('#result'); result.replaceChildren();
const text = document.createElement('p'); text.textContent = 'Your demo pathway is ready. No appointment has been booked and no answers have been sent.';
const link = document.createElement('a'); link.href = targets[value][0]; link.textContent = targets[value][1];
result.append(text, link); result.hidden = false; result.scrollIntoView({behavior: 'smooth', block: 'nearest'});
});