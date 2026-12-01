/* Notificações genéricas: a informação do encontro fica na agenda autenticada. */
self.addEventListener("push", event => {
  event.waitUntil(self.registration.showNotification("PontoAtivo", {
    body: "A previsão mudou para um encontro. Confira sua agenda.",
    tag: "pontoativo-previsao",
  }));
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(new URL("/#encontros", self.location.origin).href));
});
