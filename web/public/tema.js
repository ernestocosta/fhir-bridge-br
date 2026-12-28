// Roda antes da primeira pintura, para a página não piscar clara em quem usa o modo noturno.
// É um arquivo à parte porque a política de segurança não aceita script dentro do HTML.
;(function () {
  var salvo = null
  try {
    salvo = localStorage.getItem('tema')
  } catch (e) {}
  var escuro = salvo ? salvo === 'escuro' : matchMedia('(prefers-color-scheme: dark)').matches
  document.documentElement.dataset.tema = escuro ? 'escuro' : 'claro'
})()
