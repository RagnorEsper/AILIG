# AILIG Project Lock 0.1

Status: contrato bootstrap normativo e reproduzível.

`ailig lock PROJECT STORE` resolve cada requisito do manifesto 0.3 exclusivamente no
store local validado. A maior versão compatível é escolhida; se a mesma versão possuir
mais de um hash de build, a resolução falha como ambígua em vez de escolher por ordem
acidental.

Cada entrada fixa `name`, `version` e `build_sha256`. O lock contém o hash integral do
manifesto, ordem canônica e `lock_sha256`, sem caminhos físicos ou timestamps. Escrita
é atômica e repetir a resolução com o mesmo store preserva exatamente os bytes.

O lock ainda não autoriza código de dependência no linker. Esse passo só será liberado
quando o build 0.3 validar novamente cada build fixado, incorporar suas fontes/CIR e
provar ausência de módulos duplicados e dependências transitivas não declaradas.
