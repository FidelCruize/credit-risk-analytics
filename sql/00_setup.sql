/* ============================================================
   PortfolioDB setup for the Credit Risk project
   Run once in SSMS, connected to localhost.
   Safe to re-run.
   ============================================================ */

IF DB_ID('PortfolioDB') IS NULL
    CREATE DATABASE PortfolioDB;
GO

USE PortfolioDB;
GO

IF SCHEMA_ID('p01') IS NULL EXEC('CREATE SCHEMA p01');
IF SCHEMA_ID('meta') IS NULL EXEC('CREATE SCHEMA meta');
GO

IF OBJECT_ID('meta.load_log') IS NULL
CREATE TABLE meta.load_log (
    load_id       INT IDENTITY(1,1) PRIMARY KEY,
    project_code  CHAR(3)        NOT NULL,
    table_name    NVARCHAR(256)  NOT NULL,
    source_file   NVARCHAR(400)  NOT NULL,
    row_count     INT            NOT NULL,
    column_count  INT            NOT NULL,
    loaded_at     DATETIME2(0)   NOT NULL DEFAULT SYSDATETIME()
);
GO

/* Quick check */
SELECT name FROM sys.schemas WHERE name IN ('p01', 'meta');
