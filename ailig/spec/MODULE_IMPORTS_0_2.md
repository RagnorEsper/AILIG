# AILIG-G Module Imports 0.2

Status: contrato bootstrap executável com implementações independentes Python/Rust.

Imports aparecem entre `module` e `profile`, em ordem crescente pelo alias:

```ailig
import library.math::add as add
```

Somente funções `export` podem ser importadas. O alias é obrigatório, local ao módulo,
não pode colidir com uma função local e é o nome usado em `call`. Módulos e funções não
são descobertos implicitamente. O conjunto completo de fontes e o módulo/entrypoint de
entrada são entradas explícitas do compilador.

O grafo de imports deve ser acíclico. Depois da resolução, cada função recebe um símbolo
interno `f-SHA256(module NUL function)`. Um mapa canônico liga `module::function` ao
símbolo, mantendo nomes humanos sem introduzir colisões na CIR. Somente o entrypoint
declarado permanece exportado no módulo ligado; dependências tornam-se internas.

Resolução não acessa rede, relógio ou ordem do filesystem. Caminhos lógicos são usados
apenas para ordenar as entradas; a identidade semântica vem das declarações de módulo.

As duas implementações devem produzir interface, corpos e mapa de símbolos byte a byte
equivalentes para a mesma entrada. O comando de conformidade é
`compile-g-module-set-0.2 SOURCES ENTRY_MODULE ENTRYPOINT`, onde `SOURCES` é um objeto
JSON `caminho lógico -> fonte` inline ou em arquivo.
