# Smart Price Tag

**Etiqueta eletrônica de preços com visor e-paper, Wi-Fi e gerenciamento pela web.**

O Smart Price Tag é um protótipo desenvolvido para a disciplina **PCS3858 - Laboratório de Sistemas Embarcados**, da Escola Politécnica da Universidade de São Paulo. O projeto reúne hardware, firmware e uma aplicação de gerenciamento para atualizar preços e promoções em etiquetas de prateleira, aproveitando a rede Wi-Fi existente no estabelecimento.

A proposta é reduzir a troca manual de etiquetas de papel e facilitar a manutenção das informações de produtos em comércios de pequeno e médio porte. O escopo desenvolvido compreende uma etiqueta física funcional, a infraestrutura local de comunicação e a aplicação que cadastra os produtos, publica as configurações e acompanha o estado dos dispositivos.

## Como o sistema funciona

O administrador acessa a aplicação pelo navegador, cadastra um produto e o vincula a uma etiqueta. As alterações são armazenadas no banco local e publicadas em um broker MQTT, que mantém a configuração mais recente disponível para o próximo despertar do dispositivo.

```mermaid
flowchart LR
    A[Administrador no navegador] <--> W[Aplicação web e banco local]
    W -->|Configuração retida| M[Broker MQTT Mosquitto]
    M -->|Produto, preço e promoção| E[Etiqueta ESP32 com e-paper]
    E -->|Versão aplicada e telemetria| M
    M -->|Estado da etiqueta| W
```

A etiqueta permanece em **deep sleep** na maior parte do tempo. Ela desperta pelo temporizador ou pelo botão, conecta-se à rede, busca a configuração, verifica sua autenticidade e atualiza o visor quando necessário. Ao terminar, publica seu estado e volta a dormir. O e-paper mantém a imagem durante o repouso.

Essa escolha economiza energia e permite receber atualizações mesmo após um período desconectado: a configuração fica retida no broker. Durante o sono, a etiqueta não recebe comandos; o botão permite antecipar a próxima consulta. Aplicação e broker operam na rede local, e o firmware utiliza sincronização de horário pela rede para tratar o vencimento das promoções.

## Principais funcionalidades

- **Catálogo de produtos:** cadastro, edição e exclusão, com nome, descrição, preço e código EAN-13; validação do código de barras e geração de códigos pelo formulário.
- **Preço por unidade:** cálculo opcional por litro, quilograma, grama, unidade e outras medidas, com prévia da descrição e ajuste do espaço disponível para o texto.
- **Gerenciamento de etiquetas:** identificação pelo MAC, vínculo entre produto e dispositivo e preparação das informações que serão exibidas.
- **Promoções com término definido:** preço promocional, destaque em vermelho e preço anterior riscado no visor; o firmware decide o retorno ao layout normal a partir do horário de término.
- **Publicação e acompanhamento:** envio da configuração mais recente, republicação e histórico das mensagens, com indicação de preparação, confirmação pelo broker e versão informada pela etiqueta.
- **Monitoramento:** último contato, versão aplicada, tensão da bateria, intensidade do sinal Wi-Fi e versão do firmware, apresentados em uma interface responsiva.
- **Autenticação e controle de acesso:** login na aplicação, credenciais e permissões MQTT por etiqueta, configurações assinadas com HMAC-SHA256 e verificação de sequência no firmware.
- **Persistência e recuperação:** catálogo e histórico em SQLite, configuração retida no broker e última configuração válida guardada na memória não volátil da etiqueta.

A confirmação do broker indica que a mensagem foi recebida por ele. A confirmação da etiqueta é acompanhada separadamente, pela versão que ela informa em seu estado.

## Componentes do projeto

| Componente | Papel no sistema |
|---|---|
| **ESP32 DevKit V1 / ESP32-WROOM-32** | Executa o firmware, conecta-se ao Wi-Fi e controla os ciclos de atividade e repouso. |
| **Visor WeAct e-paper de 2,9 polegadas** | Exibe nome, descrição, preço e EAN-13 em 296 × 128 pixels, nas cores preto, branco e vermelho, por interface SPI. |
| **Alimentação e controles** | Bateria Li-Po de 3,7 V e 1800 mAh, carregador TP4056 com proteção, regulador buck-boost de 3,3 V, chave liga/desliga, botão de despertar e circuito de medição da bateria. |
| **Firmware em C++ / Arduino e PlatformIO** | Integra conectividade, autenticação, interpretação das mensagens, renderização, persistência e gerenciamento de energia. Há ambientes para demonstração, operação e testes de bancada. |
| **Aplicação Python / FastAPI** | Fornece a interface web em português, com páginas Jinja2, CSS e JavaScript, regras de catálogo e armazenamento SQLite/SQLModel. |
| **Mosquitto / MQTT** | Intermedeia a troca de configurações e estados entre aplicação e etiquetas na rede local. |

## Implementação e validação

O desenvolvimento foi dividido em duas frentes: **firmware da etiqueta** e **software de gerenciamento**, integradas por um contrato de mensagens MQTT. Além do código, foram desenvolvidos testes automatizados da aplicação, testes de autenticação e código de barras do firmware, uma ferramenta de publicação de mensagens e um programa de bancada para o hardware.

Os testes integrados registrados no relatório do projeto demonstraram a atualização do visor, a aplicação de promoções, o retorno ao layout normal sem nova publicação e a correspondência dos códigos de autenticação entre aplicação e etiqueta. Foram medidos aproximadamente **19 s para o redesenho**, **24,4 s para o ciclo completo acionado pelo botão** e **1,95 s para um ciclo sem redesenho**.

O protótipo também tem limitações documentadas: a leitura da tensão da bateria requer calibração; o agendamento de término da promoção apresentou atraso; e a autonomia de longo prazo não foi comprovada com a placa de desenvolvimento. A reversão da promoção sem rede e os cenários de falha do sistema integrado ainda precisam de validação específica. A descrição com preço unitário promocional, adicionada à aplicação, também exige integração no firmware para acompanhar a troca entre preço normal e promocional.

## Estrutura do repositório e roteiro para avaliação

A entrega é organizada como um **monorepo**, reunindo software e firmware para facilitar a correção, a reprodução do projeto e a consulta às duas partes da comunicação. A árvore abaixo representa a estrutura consolidada **após o merge da branch `firmware/s4-ambiente` com a frente de aplicação**. Nesta branch, `web-app/` já está disponível; `firmware/`, `tools/` e `CONTRATO.md` serão incorporados pelo merge.

```text
smart-price-tag/
├── README.md                  # Visão geral do projeto
├── CONTRATO.md                # Mensagens, tópicos e regras da integração MQTT
├── firmware/
│   ├── README.md              # Montagem, configuração, compilação e gravação
│   ├── platformio.ini         # Ambientes demo, prod e bancada
│   ├── include/               # Pinos, configuração e interfaces de hardware
│   ├── src/                   # Ciclo principal e programa de bancada
│   ├── lib/                   # Módulos do firmware
│   └── test/                  # Testes do firmware
├── web-app/
│   ├── README.md              # Instalação e operação da aplicação e do broker
│   ├── smart_price_tag/       # Backend, páginas e arquivos estáticos
│   ├── broker/                # Exemplos públicos de configuração e permissões
│   ├── tests/                 # Testes automatizados da aplicação e da integração
│   └── run-*.sh               # Scripts de execução local
└── tools/
    └── publicar_config.py     # Publicação e conferência de mensagens de teste
```

Para navegar e avaliar o projeto:

1. Consulte o [README da aplicação](web-app/README.md) para instalar as dependências, preparar o administrador e iniciar a interface e o broker.
2. Consulte o [README do firmware](https://github.com/Henrique-God/smart-price-tag/blob/firmware/s4-ambiente/firmware/README.md) para configurar a placa, compilar, gravar e acompanhar a execução pelo monitor serial.
3. Leia o [contrato de comunicação](https://github.com/Henrique-God/smart-price-tag/blob/firmware/s4-ambiente/CONTRATO.md) para relacionar as mensagens publicadas pela aplicação às verificações executadas na etiqueta.
4. Explore `web-app/tests/`, `firmware/test/` e `tools/` para conferir os testes e ferramentas de apoio. Até a consolidação, os dois últimos diretórios estão na [branch do firmware](https://github.com/Henrique-God/smart-price-tag/tree/firmware/s4-ambiente).

Os links da frente embarcada apontam para sua branch enquanto o merge não ocorre; os caminhos da árvore serão os mesmos na entrega consolidada. Os READMEs de cada componente concentram as instruções técnicas de execução.

Este repositório é público. Senhas, chaves, credenciais Wi-Fi/MQTT, bancos de dados de uso local e arquivos privados de configuração são preparados em cada ambiente e não fazem parte dos exemplos versionados.
