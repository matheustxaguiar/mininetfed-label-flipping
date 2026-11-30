# Créditos e licenças

O código novo e a adaptação do caso MNIST são disponibilizados sob MIT (LICENSE). Preservam-se os créditos e licenças dos componentes de terceiros:

- MininetFed2.0: LPRM/UFES, MIT. Fonte e licença em third_party/mininetfed; commit-base e mudanças locais em third_party/PROVENANCE.json e local-changes.patch.
- Containernet: fork de Mininet, licença BSD e autores originais preservados em third_party/containernet/LICENSE.
- Mininet-WiFi: licença BSD e autores originais preservados em third_party/mininet-wifi/LICENSE. Incluído porque a versão de Containernet empregada importa módulos mn_wifi mesmo no cenário cabeado.
- Templates LaTeX SBC: arquivos sbc-template.sty, sbc.bst e caption2.sty preservam seus cabeçalhos/condições próprios. Não se atribui sua autoria a Matheus.
- MNIST: dados de Yann LeCun, Corinna Cortes e Christopher J.C.Burges, distribuídos por link ao arquivo usado pelo Keras. Não são incluídos neste Git; a licença MIT do código não transfere direitos sobre o dataset ou artigos citados.

Não são publicados os PDFs dos trabalhos de terceiros da bibliografia. O PDF em pdf/ é o manuscrito deste projeto. Patches de compatibilidade e mudanças locais estão identificados; não se afirma que foram incorporados aos projetos upstream.
