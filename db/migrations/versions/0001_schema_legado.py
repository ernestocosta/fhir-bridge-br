"""Schema legado no estilo de ERP hospitalar brasileiro.

Tabelas e colunas em português e maiúsculas (o Postgres dobra identificadores
não citados para minúsculas, como faria qualquer ERP migrado de Oracle),
chaves numéricas, códigos internos de 1 letra e "sujeira" proposital:
datas e horas em colunas separadas, campos opcionais nulos, sexo 'M'/'F'/'I'
e CID-10 sem ponto. A camada de mapeamento FHIR existe para lidar com isso.

Revision ID: 0001
Revises:
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA_DDL = """
CREATE SCHEMA IF NOT EXISTS ERP;

-- ---------------------------------------------------------------------------
-- Estrutura organizacional
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.UNIDADE (
    CD_UNIDADE      INTEGER       PRIMARY KEY,
    NM_UNIDADE      VARCHAR(120)  NOT NULL,
    NM_FANTASIA     VARCHAR(80),
    NR_CNES         CHAR(7),
    NR_CNPJ         CHAR(14),
    DS_ENDERECO     VARCHAR(150),
    NM_CIDADE       VARCHAR(80),
    SG_UF           CHAR(2),
    NR_CEP          CHAR(8),
    NR_TELEFONE     VARCHAR(20),
    SN_ATIVO        CHAR(1)       NOT NULL DEFAULT 'S' CHECK (SN_ATIVO IN ('S', 'N'))
);
COMMENT ON TABLE ERP.UNIDADE IS 'Estabelecimentos (hospital e unidades satélite)';

CREATE TABLE ERP.SETOR (
    CD_SETOR        INTEGER       PRIMARY KEY,
    CD_UNIDADE      INTEGER       NOT NULL REFERENCES ERP.UNIDADE (CD_UNIDADE),
    NM_SETOR        VARCHAR(80)   NOT NULL,
    -- A=Ambulatório U=Urgência/Emergência I=Internação T=UTI L=Laboratório F=Farmácia
    TP_SETOR        CHAR(1)       NOT NULL CHECK (TP_SETOR IN ('A', 'U', 'I', 'T', 'L', 'F')),
    SN_ATIVO        CHAR(1)       NOT NULL DEFAULT 'S' CHECK (SN_ATIVO IN ('S', 'N'))
);
CREATE INDEX IX_SETOR_UNIDADE ON ERP.SETOR (CD_UNIDADE);

CREATE TABLE ERP.PRESTADOR (
    CD_PRESTADOR    INTEGER       PRIMARY KEY,
    NM_PRESTADOR    VARCHAR(120)  NOT NULL,
    NR_CPF          CHAR(11),
    TP_SEXO         CHAR(1),
    -- CRM (médico) ou COREN (enfermagem)
    TP_CONSELHO     VARCHAR(6)    NOT NULL CHECK (TP_CONSELHO IN ('CRM', 'COREN')),
    NR_CONSELHO     VARCHAR(10)   NOT NULL,
    SG_UF_CONSELHO  CHAR(2)       NOT NULL,
    CD_CBO          VARCHAR(6),
    DS_ESPECIALIDADE VARCHAR(80),
    NR_TELEFONE     VARCHAR(20),
    DS_EMAIL        VARCHAR(120),
    SN_ATIVO        CHAR(1)       NOT NULL DEFAULT 'S' CHECK (SN_ATIVO IN ('S', 'N'))
);

-- ---------------------------------------------------------------------------
-- Pacientes
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.PACIENTE (
    CD_PACIENTE     INTEGER       PRIMARY KEY,
    NM_PACIENTE     VARCHAR(120)  NOT NULL,
    NM_SOCIAL       VARCHAR(120),
    -- M=Masculino F=Feminino I=Ignorado (NULL quando não informado)
    TP_SEXO         CHAR(1)       CHECK (TP_SEXO IN ('M', 'F', 'I')),
    DT_NASCIMENTO   DATE,
    NR_CPF          CHAR(11),
    NR_CNS          CHAR(15),
    NM_MAE          VARCHAR(120),
    -- S=Solteiro C=Casado V=Viúvo D=Divorciado U=União estável
    TP_ESTADO_CIVIL CHAR(1),
    NR_FONE         VARCHAR(20),
    NR_CELULAR      VARCHAR(20),
    DS_EMAIL        VARCHAR(120),
    DS_ENDERECO     VARCHAR(150),
    NR_ENDERECO     VARCHAR(10),
    DS_COMPLEMENTO  VARCHAR(60),
    NM_BAIRRO       VARCHAR(80),
    NM_CIDADE       VARCHAR(80),
    SG_UF           CHAR(2),
    NR_CEP          CHAR(8),
    SN_OBITO        CHAR(1)       NOT NULL DEFAULT 'N' CHECK (SN_OBITO IN ('S', 'N')),
    DT_OBITO        DATE,
    DT_CADASTRO     TIMESTAMP     NOT NULL,
    SN_ATIVO        CHAR(1)       NOT NULL DEFAULT 'S' CHECK (SN_ATIVO IN ('S', 'N'))
);
CREATE INDEX IX_PACIENTE_CPF ON ERP.PACIENTE (NR_CPF);
CREATE INDEX IX_PACIENTE_CNS ON ERP.PACIENTE (NR_CNS);
CREATE INDEX IX_PACIENTE_NASC ON ERP.PACIENTE (DT_NASCIMENTO);
CREATE INDEX IX_PACIENTE_NOME ON ERP.PACIENTE (NM_PACIENTE);

-- ---------------------------------------------------------------------------
-- Atendimentos
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.ATENDIMENTO (
    CD_ATENDIMENTO  INTEGER       PRIMARY KEY,
    CD_PACIENTE     INTEGER       NOT NULL REFERENCES ERP.PACIENTE (CD_PACIENTE),
    CD_PRESTADOR    INTEGER       REFERENCES ERP.PRESTADOR (CD_PRESTADOR),
    CD_SETOR        INTEGER       NOT NULL REFERENCES ERP.SETOR (CD_SETOR),
    -- A=Ambulatorial U=Urgência I=Internação
    TP_ATENDIMENTO  CHAR(1)       NOT NULL CHECK (TP_ATENDIMENTO IN ('A', 'U', 'I')),
    DT_ATENDIMENTO  DATE          NOT NULL,
    HR_ATENDIMENTO  TIME,
    DT_ALTA         DATE,
    HR_ALTA         TIME,
    -- A=Aberto F=Fechado (alta dada) C=Cancelado
    TP_STATUS       CHAR(1)       NOT NULL CHECK (TP_STATUS IN ('A', 'F', 'C')),
    DS_QUEIXA       VARCHAR(250),
    -- 1=Alta melhorado 2=Alta a pedido 3=Transferência 4=Óbito
    CD_MOT_ALTA     SMALLINT
);
CREATE INDEX IX_ATEND_PACIENTE ON ERP.ATENDIMENTO (CD_PACIENTE);
CREATE INDEX IX_ATEND_PRESTADOR ON ERP.ATENDIMENTO (CD_PRESTADOR);
CREATE INDEX IX_ATEND_SETOR ON ERP.ATENDIMENTO (CD_SETOR);
CREATE INDEX IX_ATEND_DATA ON ERP.ATENDIMENTO (DT_ATENDIMENTO);

-- ---------------------------------------------------------------------------
-- Diagnósticos (CID-10 armazenado sem ponto, como em muitos legados)
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.CID (
    CD_CID          VARCHAR(4)    PRIMARY KEY,
    DS_CID          VARCHAR(250)  NOT NULL
);

CREATE TABLE ERP.DIAGNOSTICO_ATENDIMENTO (
    CD_DIAGNOSTICO_ATEND INTEGER  PRIMARY KEY,
    CD_ATENDIMENTO  INTEGER       NOT NULL REFERENCES ERP.ATENDIMENTO (CD_ATENDIMENTO),
    CD_CID          VARCHAR(4)    NOT NULL REFERENCES ERP.CID (CD_CID),
    -- P=Principal S=Secundário
    TP_DIAGNOSTICO  CHAR(1)       NOT NULL CHECK (TP_DIAGNOSTICO IN ('P', 'S')),
    -- S=Confirmado N=Suspeita (NULL = não informado)
    SN_CONFIRMADO   CHAR(1)       CHECK (SN_CONFIRMADO IN ('S', 'N')),
    DT_DIAGNOSTICO  DATE          NOT NULL,
    CD_PRESTADOR    INTEGER       REFERENCES ERP.PRESTADOR (CD_PRESTADOR)
);
CREATE INDEX IX_DIAG_ATEND ON ERP.DIAGNOSTICO_ATENDIMENTO (CD_ATENDIMENTO);
CREATE INDEX IX_DIAG_CID ON ERP.DIAGNOSTICO_ATENDIMENTO (CD_CID);

-- ---------------------------------------------------------------------------
-- Sinais vitais (códigos internos; a tradução para LOINC fica no mapper)
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.TIPO_SINAL_VITAL (
    CD_TIPO_SINAL   VARCHAR(5)    PRIMARY KEY,
    DS_TIPO_SINAL   VARCHAR(60)   NOT NULL,
    DS_UNIDADE      VARCHAR(10)   NOT NULL
);

CREATE TABLE ERP.SINAL_VITAL (
    CD_SINAL_VITAL  INTEGER       PRIMARY KEY,
    CD_ATENDIMENTO  INTEGER       NOT NULL REFERENCES ERP.ATENDIMENTO (CD_ATENDIMENTO),
    CD_TIPO_SINAL   VARCHAR(5)    NOT NULL REFERENCES ERP.TIPO_SINAL_VITAL (CD_TIPO_SINAL),
    VL_SINAL        NUMERIC(6, 2),
    DT_COLETA       DATE          NOT NULL,
    HR_COLETA       TIME,
    CD_PRESTADOR    INTEGER       REFERENCES ERP.PRESTADOR (CD_PRESTADOR),
    SN_CANCELADO    CHAR(1)       NOT NULL DEFAULT 'N' CHECK (SN_CANCELADO IN ('S', 'N'))
);
CREATE INDEX IX_SINAL_ATEND ON ERP.SINAL_VITAL (CD_ATENDIMENTO);
CREATE INDEX IX_SINAL_DATA ON ERP.SINAL_VITAL (DT_COLETA);
CREATE INDEX IX_SINAL_TIPO ON ERP.SINAL_VITAL (CD_TIPO_SINAL);

-- ---------------------------------------------------------------------------
-- Exames laboratoriais
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.EXAME (
    CD_EXAME        INTEGER       PRIMARY KEY,
    NM_EXAME        VARCHAR(100)  NOT NULL,
    DS_MATERIAL     VARCHAR(30),
    DS_UNIDADE      VARCHAR(20),
    VL_REF_MIN      NUMERIC(10, 2),
    VL_REF_MAX      NUMERIC(10, 2),
    SN_ATIVO        CHAR(1)       NOT NULL DEFAULT 'S' CHECK (SN_ATIVO IN ('S', 'N'))
);

CREATE TABLE ERP.RESULTADO_EXAME (
    CD_RESULTADO    INTEGER       PRIMARY KEY,
    CD_ATENDIMENTO  INTEGER       NOT NULL REFERENCES ERP.ATENDIMENTO (CD_ATENDIMENTO),
    CD_EXAME        INTEGER       NOT NULL REFERENCES ERP.EXAME (CD_EXAME),
    DT_COLETA       DATE          NOT NULL,
    HR_COLETA       TIME,
    DT_LIBERACAO    TIMESTAMP,
    VL_RESULTADO    NUMERIC(10, 2),
    DS_RESULTADO    VARCHAR(250),
    -- P=Pendente L=Liberado C=Cancelado
    TP_STATUS       CHAR(1)       NOT NULL CHECK (TP_STATUS IN ('P', 'L', 'C')),
    CD_PRESTADOR_LIB INTEGER      REFERENCES ERP.PRESTADOR (CD_PRESTADOR)
);
CREATE INDEX IX_RESULT_ATEND ON ERP.RESULTADO_EXAME (CD_ATENDIMENTO);
CREATE INDEX IX_RESULT_EXAME ON ERP.RESULTADO_EXAME (CD_EXAME);
CREATE INDEX IX_RESULT_DATA ON ERP.RESULTADO_EXAME (DT_COLETA);

-- ---------------------------------------------------------------------------
-- Prescrições
-- ---------------------------------------------------------------------------
CREATE TABLE ERP.PRODUTO (
    CD_PRODUTO      INTEGER       PRIMARY KEY,
    DS_PRODUTO      VARCHAR(120)  NOT NULL,
    DS_PRINCIPIO_ATIVO VARCHAR(80),
    DS_CONCENTRACAO VARCHAR(30),
    -- CP=Comprimido AMP=Ampola FA=Frasco-ampola FR=Frasco BOL=Bolsa UN=Unidade
    DS_UNIDADE      VARCHAR(5)    NOT NULL,
    SN_MEDICAMENTO  CHAR(1)       NOT NULL CHECK (SN_MEDICAMENTO IN ('S', 'N')),
    SN_ATIVO        CHAR(1)       NOT NULL DEFAULT 'S' CHECK (SN_ATIVO IN ('S', 'N'))
);

CREATE TABLE ERP.PRESCRICAO (
    CD_PRESCRICAO   INTEGER       PRIMARY KEY,
    CD_ATENDIMENTO  INTEGER       NOT NULL REFERENCES ERP.ATENDIMENTO (CD_ATENDIMENTO),
    CD_PRESTADOR    INTEGER       NOT NULL REFERENCES ERP.PRESTADOR (CD_PRESTADOR),
    DT_PRESCRICAO   DATE          NOT NULL,
    HR_PRESCRICAO   TIME,
    DT_VALIDADE     TIMESTAMP,
    -- A=Ativa S=Suspensa F=Finalizada C=Cancelada
    TP_STATUS       CHAR(1)       NOT NULL CHECK (TP_STATUS IN ('A', 'S', 'F', 'C'))
);
CREATE INDEX IX_PRESC_ATEND ON ERP.PRESCRICAO (CD_ATENDIMENTO);
CREATE INDEX IX_PRESC_PRESTADOR ON ERP.PRESCRICAO (CD_PRESTADOR);
CREATE INDEX IX_PRESC_DATA ON ERP.PRESCRICAO (DT_PRESCRICAO);

CREATE TABLE ERP.ITEM_PRESCRICAO (
    CD_ITEM_PRESCRICAO INTEGER    PRIMARY KEY,
    CD_PRESCRICAO   INTEGER       NOT NULL REFERENCES ERP.PRESCRICAO (CD_PRESCRICAO),
    CD_PRODUTO      INTEGER       NOT NULL REFERENCES ERP.PRODUTO (CD_PRODUTO),
    QT_DOSE         NUMERIC(8, 2),
    DS_UNIDADE_DOSE VARCHAR(10),
    -- VO=Oral EV=Endovenosa IM=Intramuscular SC=Subcutânea INAL=Inalatória
    DS_VIA          VARCHAR(5),
    DS_FREQUENCIA   VARCHAR(20),
    NR_INTERVALO_HORAS SMALLINT,
    NR_DIAS         SMALLINT,
    SN_SE_NECESSARIO CHAR(1)      NOT NULL DEFAULT 'N' CHECK (SN_SE_NECESSARIO IN ('S', 'N')),
    DS_OBSERVACAO   VARCHAR(250),
    -- A=Ativo S=Suspenso
    TP_STATUS       CHAR(1)       NOT NULL CHECK (TP_STATUS IN ('A', 'S'))
);
CREATE INDEX IX_ITEM_PRESC ON ERP.ITEM_PRESCRICAO (CD_PRESCRICAO);
CREATE INDEX IX_ITEM_PRODUTO ON ERP.ITEM_PRESCRICAO (CD_PRODUTO);
"""


def upgrade() -> None:
    op.execute(SCHEMA_DDL)


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS ERP CASCADE")
