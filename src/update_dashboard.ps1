# Add new photos, rebuild the Excel file and refresh the report open in Power BI Desktop.
# -Watch repeats this whenever products.json or the image folders change.
param([switch]$Watch)

$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$root = Split-Path $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$excel = Join-Path $root 'data\processed\Product_Image_Master.xlsx'
$inbox = Join-Path $root 'data\new_images'

function Read-Column($connection, $query) {
    $command = $connection.CreateCommand()
    $command.CommandText = $query
    $reader = $command.ExecuteReader()
    try { while ($reader.Read()) { $reader.GetValue(0) } } finally { $reader.Close() }
}

# Power BI Desktop keeps the open model in a local Analysis Services process
function Update-PowerBI {
    $desktop = Get-Process PBIDesktop -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $desktop) {
        Write-Host 'Power BI is not open. Open powerbi\dashboard_product.pbip and click Home > Refresh.' -ForegroundColor Yellow
        return
    }
    # Add-Type fails here because it insists on loading every type's optional dependencies
    [void][Reflection.Assembly]::LoadFrom((Join-Path (Split-Path $desktop.Path) 'Microsoft.PowerBI.AdomdClient.dll'))
    $ids = (Get-Process msmdsrv -ErrorAction SilentlyContinue).Id
    $ports = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $ids -contains $_.OwningProcess } | Select-Object -ExpandProperty LocalPort -Unique

    $refreshed = 0
    foreach ($port in $ports) {
        $server = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection "Data Source=localhost:$port"
        try {
            $server.Open()
            foreach ($database in @(Read-Column $server 'SELECT [CATALOG_NAME] FROM $SYSTEM.DBSCHEMA_CATALOGS')) {
                $server.ChangeDatabase($database)
                if (@(Read-Column $server 'SELECT [Name] FROM $SYSTEM.TMSCHEMA_TABLES') -notcontains 'Product_Master') { continue }
                $command = $server.CreateCommand()
                $command.CommandText = @{ refresh = @{ type = 'full'; objects = @(@{ database = $database }) } } |
                    ConvertTo-Json -Depth 5
                [void]$command.ExecuteNonQuery()
                $refreshed++
            }
        } catch {
            Write-Host "Power BI refresh failed: $($_.Exception.Message)" -ForegroundColor Red
        } finally {
            $server.Close()
        }
    }
    if ($refreshed) {
        Write-Host 'Power BI data refreshed. Press Ctrl+S in Power BI to keep it.' -ForegroundColor Green
    } else {
        Write-Host 'The dashboard was not refreshed. Open it in Power BI, or click Home > Refresh.' -ForegroundColor Yellow
    }
}

function Invoke-Update {
    & $python (Join-Path $root 'src\add_products.py') inbox | Out-Host
    # Taken before the slow rebuild, so anything changed during it is picked up next time
    $script:done = Get-Signature
    $before = (Get-Item $excel -ErrorAction SilentlyContinue).LastWriteTimeUtc
    & $python (Join-Path $root 'src\main.py') | Out-Host
    if ((Get-Item $excel -ErrorAction SilentlyContinue).LastWriteTimeUtc -eq $before) {
        Write-Host 'The Excel file was not updated. Close it if it is open, then try again.' -ForegroundColor Red
        return
    }
    Update-PowerBI
}

function Invoke-UpdateSafely {
    try { Invoke-Update } catch { Write-Host $_.Exception.Message -ForegroundColor Red }
}

function Get-Signature {
    $files = @(Get-Item (Join-Path $root 'data\raw\products.json'))
    $files += @(Get-ChildItem (Join-Path $root 'data\images'), $inbox -File)
    ($files | ForEach-Object { "$($_.FullName)|$($_.Length)|$($_.LastWriteTimeUtc.Ticks)" }) -join ';'
}

New-Item -ItemType Directory -Force $inbox | Out-Null
Invoke-UpdateSafely
if (-not $Watch) { return }

$previous = $done
Write-Host "`nWatching for new images in $inbox. Press Ctrl+C to stop."
while ($true) {
    Start-Sleep -Seconds 3
    $current = Get-Signature
    # Wait until two checks match, so a file that is still being copied is left alone
    if ($current -ne $done -and $current -eq $previous) { Invoke-UpdateSafely }
    $previous = $current
}
