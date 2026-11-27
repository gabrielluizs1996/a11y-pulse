# ADR 0010 — Política de URL monitorada e prevenção de SSRF

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

A Etapa 1 introduz o cadastro de URLs monitoradas. Nas Etapas 2 e 3, essas URLs serão buscadas pelo crawler e pelo motor de auditoria. Se uma URL puder apontar para `localhost`, para uma interface interna ou para o metadata service da cloud, o bundle de execução passa a ter um vetor de SSRF contra a própria infraestrutura do A11yPulse.

A validação também precisa ser determinística e testável sem rede: regras que dependem de DNS ou de uma requisição real não podem viver no domínio nem rodar em testes unitários.

## Decisão

Validar e canonizar a URL no domínio, em `domain/projects/rules.py` (`validate_monitored_url`), antes de qualquer persistência:

- somente os schemes `http` e `https`;
- sem credenciais embutidas (`userinfo`) e sem barra invertida;
- sem host `localhost`, `localhost.localdomain` ou sufixos `.localhost`, `.local` e `.internal`;
- sem endereços IP privados, loopback, link-local, multicast, reservados ou unspecified;
- canonização estável: scheme e host em minúsculas, ponto final do host removido, porta padrão omitida, caminho vazio virado `/` e fragmento descartado.

A duplicidade é avaliada pela forma canonizada, por aplicação e ambiente (`UrlEnvironment`), com comparação case-insensitive do ambiente.

A validação do domínio **não faz DNS, não conecta e não resolve redirects**. Como a resolução pode mudar depois do cadastro (DNS rebinding, redirect para IP interno), toda busca futura deve repetir a checagem de host/IP imediatamente antes do fetch, já com o endereço resolvido, nas Etapas 2 e 3.

## Alternativas consideradas

- **Aceitar qualquer URL e validar só no crawler:** deixaria a porta de entrada aberta e espalharia a regra entre módulos; a falha só apareceria depois de persistir o dado.
- **Bloquear por regex de domínio:** frágil diante de representações alternativas de IP (decimal, hexadecimal, IPv6) e de nomes internos.
- **Resolver DNS no cadastro:** introduziria I/O e não impediria rebinding; daria falsa sensação de segurança.
- **Permitir hosts privados em ambiente de desenvolvimento:** criaria uma exceção difícil de controlar em produção; ambiente de teste usa o mesmo domínio puro, sem fetch real.

## Consequências

- Regras de SSRF ficam no domínio, cobertas por testes sem banco, sem rede e sem framework.
- Nomes e URLs inválidas são rejeitadas antes da persistência e retornam erro de domínio, não erro de infraestrutura.
- A lista de hostnames bloqueados é conservadora e pode gerar falsos positivos; ajustes devem vir com teste e atualização desta ADR.
- A proteção ainda é parcial até a revalidação no momento do fetch, que é pré-requisito explícito das Etapas 2 e 3.
