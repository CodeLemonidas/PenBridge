Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()

$projectRoot = Split-Path -Parent $PSScriptRoot
$assets = Join-Path $projectRoot 'desktop-assets'
$graphite = [Drawing.ColorTranslator]::FromHtml('#17181C')
$cream = [Drawing.ColorTranslator]::FromHtml('#F3DFC1')
$lilac = [Drawing.ColorTranslator]::FromHtml('#C9A6FF')
$cyan = [Drawing.ColorTranslator]::FromHtml('#368F8B')
$waitingRing = [Drawing.ColorTranslator]::FromHtml('#6F675E')
$fonts = [Drawing.Text.PrivateFontCollection]::new()
$fonts.AddFontFile((Join-Path $assets 'Urbanist.ttf'))
$urbanist = $fonts.Families[0]

$form = [Windows.Forms.Form]::new()
$form.Text = 'PenBridge'
$windowIcon = [Drawing.Icon]::new((Join-Path $assets 'penbridge.ico'))
$form.Icon = $windowIcon
$form.ClientSize = [Drawing.Size]::new(445, 295)
$form.AutoScaleDimensions = [Drawing.SizeF]::new(96, 96)
$form.AutoScaleMode = 'Dpi'
$form.FormBorderStyle = 'None'
$form.MaximizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.BackColor = $graphite
$form.ForeColor = $cream
$form.Font = [Drawing.Font]::new('Segoe UI', 11)
$form.Add_Paint({
    param($sender, $eventArgs)
    $pen = [Drawing.Pen]::new($cream)
    try { $eventArgs.Graphics.DrawRectangle($pen, 0, 0, $sender.ClientSize.Width - 1, $sender.ClientSize.Height - 1) }
    finally { $pen.Dispose() }
})

function Add-PenBridgeControl($control, $x, $y, $width, $height) {
    $control.SetBounds($x, $y, $width, $height)
    $form.Controls.Add($control)
    return $control
}

function Set-PenBridgeTypography($control, $pixelSize) {
    $control.Font = [Drawing.Font]::new($urbanist, $pixelSize, [Drawing.FontStyle]::Regular, [Drawing.GraphicsUnit]::Pixel)
    $control.UseCompatibleTextRendering = $true
}

function New-PenBridgeFlatButton {
    $button = [Windows.Forms.Button]::new()
    $button.FlatStyle = 'Flat'
    $button.FlatAppearance.BorderSize = 0
    $button.FlatAppearance.MouseOverBackColor = $graphite
    $button.FlatAppearance.MouseDownBackColor = $graphite
    $button.BackColor = $graphite
    $button.Cursor = [Windows.Forms.Cursors]::Hand
    return $button
}

$logo = Add-PenBridgeControl ([Windows.Forms.PictureBox]::new()) 24 23 133 81
$logoBitmap = [Drawing.Bitmap]::new((Join-Path $assets 'logo.png'))
$logo.Image = $logoBitmap
$logo.SizeMode = 'Zoom'
$logo.AccessibleName = 'PenBridge'

$close = Add-PenBridgeControl (New-PenBridgeFlatButton) 390 24 30 30
$closeBitmap = [Drawing.Bitmap]::new((Join-Path $assets 'close.png'))
$closeHoverBitmap = [Drawing.Bitmap]::new((Join-Path $assets 'close-hover.png'))
$closePressedBitmap = [Drawing.Bitmap]::new((Join-Path $assets 'close-pressed.png'))
$closeVisual = @{ Hover = $false; MousePressed = $false; KeyboardPressed = $false }

function Update-PenBridgeCloseImage {
    $close.BackgroundImage = if ($closeVisual.KeyboardPressed -or ($closeVisual.Hover -and $closeVisual.MousePressed)) {
        $closePressedBitmap
    } elseif ($closeVisual.Hover) {
        $closeHoverBitmap
    } else {
        $closeBitmap
    }
}

$close.BackgroundImage = $closeBitmap
$close.BackgroundImageLayout = 'Zoom'
$close.AccessibleName = 'Zamknij okno'
$close.Add_MouseEnter({ $closeVisual.Hover = $true; Update-PenBridgeCloseImage })
$close.Add_MouseLeave({ $closeVisual.Hover = $false; Update-PenBridgeCloseImage })
$close.Add_MouseMove({
    param($sender, $eventArgs)
    $closeVisual.Hover = $sender.ClientRectangle.Contains($eventArgs.Location)
    Update-PenBridgeCloseImage
})
$close.Add_MouseDown({
    param($sender, $eventArgs)
    if ($eventArgs.Button -eq [Windows.Forms.MouseButtons]::Left) {
        $closeVisual.MousePressed = $true
        $closeVisual.Hover = $sender.ClientRectangle.Contains($eventArgs.Location)
        Update-PenBridgeCloseImage
    }
})
$close.Add_MouseUp({
    param($sender, $eventArgs)
    if ($eventArgs.Button -eq [Windows.Forms.MouseButtons]::Left) {
        $closeVisual.MousePressed = $false
        $closeVisual.Hover = $sender.ClientRectangle.Contains($eventArgs.Location)
        Update-PenBridgeCloseImage
    }
})
$close.Add_MouseCaptureChanged({
    if (!$close.Capture) { $closeVisual.MousePressed = $false; Update-PenBridgeCloseImage }
})
$close.Add_KeyDown({
    param($sender, $eventArgs)
    if ($eventArgs.KeyCode -eq [Windows.Forms.Keys]::Space) {
        $closeVisual.KeyboardPressed = $true
        Update-PenBridgeCloseImage
    }
})
$close.Add_KeyUp({
    param($sender, $eventArgs)
    if ($eventArgs.KeyCode -eq [Windows.Forms.Keys]::Space) {
        $closeVisual.KeyboardPressed = $false
        Update-PenBridgeCloseImage
    }
})
$close.Add_LostFocus({ $closeVisual.KeyboardPressed = $false; Update-PenBridgeCloseImage })
$form.Add_Deactivate({
    $closeVisual.Hover = $false
    $closeVisual.MousePressed = $false
    $closeVisual.KeyboardPressed = $false
    Update-PenBridgeCloseImage
})
$close.Add_Click({ $form.Close() })

$drag = @{ Cursor = $null; Window = $null }
$logo.Cursor = [Windows.Forms.Cursors]::SizeAll
$logo.Add_MouseDown({
    param($sender, $eventArgs)
    if ($eventArgs.Button -eq [Windows.Forms.MouseButtons]::Left) {
        $drag.Cursor = [Windows.Forms.Cursor]::Position
        $drag.Window = $form.Location
        $sender.Capture = $true
    }
})
$logo.Add_MouseMove({
    if ($null -ne $drag.Cursor -and [Windows.Forms.Control]::MouseButtons -eq [Windows.Forms.MouseButtons]::Left) {
        $cursor = [Windows.Forms.Cursor]::Position
        $form.Location = [Drawing.Point]::new(
            $drag.Window.X + $cursor.X - $drag.Cursor.X,
            $drag.Window.Y + $cursor.Y - $drag.Cursor.Y
        )
    }
})
$logo.Add_MouseCaptureChanged({ $drag.Cursor = $null })

$indicator = Add-PenBridgeControl ([Windows.Forms.Panel]::new()) 24 114 13 13
$indicator.Add_Paint({
    param($sender, $eventArgs)
    $eventArgs.Graphics.SmoothingMode = 'AntiAlias'
    $size = [Math]::Min($sender.Width, $sender.Height) - 1
    $brush = [Drawing.SolidBrush]::new($cyan)
    $pen = [Drawing.Pen]::new($waitingRing)
    try {
        if ($sender.Tag -eq 'connected') { $eventArgs.Graphics.FillEllipse($brush, 0, 0, $size, $size) }
        else { $eventArgs.Graphics.DrawEllipse($pen, 0, 0, $size, $size) }
    } finally { $brush.Dispose(); $pen.Dispose() }
})
$status = Add-PenBridgeControl ([Windows.Forms.Label]::new()) 43 109 377 24
Set-PenBridgeTypography $status 12
$status.TextAlign = 'MiddleLeft'
$status.Text = 'STARTING'
$code = Add-PenBridgeControl ([Windows.Forms.Label]::new()) 24 128 397 118
Set-PenBridgeTypography $code 72
$code.TextAlign = 'MiddleCenter'
$code.AccessibleName = 'Kod parowania'

$address = Add-PenBridgeControl (New-PenBridgeFlatButton) 169 259 252 21
Set-PenBridgeTypography $address 16
$address.ForeColor = $lilac
$address.TextAlign = 'MiddleRight'
$address.AccessibleName = 'Kopiuj adres dla iPada'
$address.Enabled = $false
$toolTip = [Windows.Forms.ToolTip]::new()
$toolTip.SetToolTip($address, 'Kliknij, aby skopiować adres')
$toolTip.SetToolTip($close, 'Zamknij PenBridge')

$select = Add-PenBridgeControl ([Windows.Forms.ComboBox]::new()) 24 143 260 30
$select.DropDownStyle = 'DropDownList'
$select.AccessibleName = 'Adres IP karty sieciowej'
$select.Visible = $false
$use = Add-PenBridgeControl ([Windows.Forms.Button]::new()) 292 143 128 30
$use.Text = 'Wybierz adres'
$use.Visible = $false

function Show-PenBridgeNetworkSelection([string[]]$addresses) {
    $status.Text = 'Wybierz adres karty w sieci iPada'
    $code.Visible = $false
    $address.Visible = $false
    $select.Items.Clear()
    $select.Items.AddRange($addresses)
    $select.SelectedIndex = 0
    $select.Visible = $true
    $use.Visible = $true
    $select.BringToFront()
    $use.BringToFront()
    [void]$select.Focus()
}

$menu = [Windows.Forms.ContextMenuStrip]::new()
$showCode = $menu.Items.Add('Pokaż kod')
$showCode.Enabled = $false
$revoke = $menu.Items.Add('Cofnij dostęp iPada')
$revoke.Enabled = $false
$form.ContextMenuStrip = $menu

$python = Join-Path $projectRoot 'runtime\python.exe'
$start = [Diagnostics.ProcessStartInfo]::new()
$start.WorkingDirectory = $PSScriptRoot
$start.FileName = $python
$start.Arguments = '-B -X utf8 bridge.py --preview --desktop'
$start.UseShellExecute = $false
$start.CreateNoWindow = $true
$start.RedirectStandardInput = $true
$start.RedirectStandardOutput = $true
$start.RedirectStandardError = $true
$start.StandardOutputEncoding = [Text.Encoding]::UTF8
$start.StandardErrorEncoding = [Text.Encoding]::UTF8
$process = [Diagnostics.Process]::Start($start)
$state = @{ Line = $process.StandardOutput.ReadLineAsync(); Errors = $process.StandardError.ReadToEndAsync(); Code = ''; Connected = $false }
$address.Add_Click({ if ($address.Text) { [Windows.Forms.Clipboard]::SetText($address.Text) } })
$showCode.Add_Click({ $code.Text = $state.Code })
$revoke.Add_Click({ if (!$process.HasExited) { $process.StandardInput.WriteLine('REVOKE') } })
$use.Add_Click({
    if ($select.SelectedItem -and !$process.HasExited) {
        $process.StandardInput.WriteLine([string]$select.SelectedItem)
        $select.Visible = $false
        $use.Visible = $false
        $address.Visible = $true
        $code.Visible = $true
        $status.Text = 'Uruchamianie…'
    }
})

$timer = [Windows.Forms.Timer]::new()
$timer.Interval = 100
$timer.Add_Tick({
    while ($state.Line -and $state.Line.IsCompleted) {
        $line = $state.Line.GetAwaiter().GetResult()
        if ($null -eq $line) { $state.Line = $null; break }
        $state.Line = $process.StandardOutput.ReadLineAsync()
        switch -Regex ($line) {
            '^NETWORK (.+)$' {
                Show-PenBridgeNetworkSelection ($Matches[1] -split ' ')
            }
            '(http://\d+\.\d+\.\d+\.\d+:\d+/)$' { $address.Text = $Matches[1]; $address.Enabled = $true; $revoke.Enabled = $true }
            '^Kod parowania: (\d{3})(\d{3})$' {
                $state.Code = $Matches[1] + ' ' + $Matches[2]
                if (!$state.Connected -or $code.Text) { $code.Text = $state.Code }
            }
            '^STATE (\w+)$' {
                $state.Connected = $Matches[1] -eq 'connected'
                $verticalScale = $form.CurrentAutoScaleDimensions.Height / 96
                $logo.Top = [int]($verticalScale * $(if ($state.Connected) { 27 } else { 23 }))
                $indicator.Top = [int]($verticalScale * $(if ($state.Connected) { 118 } else { 114 }))
                $status.Top = [int]($verticalScale * $(if ($state.Connected) { 113 } else { 109 }))
                $indicator.Tag = $Matches[1]
                $indicator.Invalidate()
                $status.Text = switch ($Matches[1]) {
                    'connected' { 'CONNECTED' }
                    'disconnected' { 'DISCONNECTED' }
                    default { 'WAITING' }
                }
                $showCode.Enabled = $state.Connected
                $code.Text = if ($state.Connected) { '' } else { $state.Code }
            }
        }
    }
    if ($process.HasExited -and $null -eq $state.Line) {
        $timer.Stop()
        $indicator.Tag = 'disconnected'
        $indicator.Invalidate()
        $status.Text = 'Serwer zakończył pracę'
        $address.Enabled = $false
        $showCode.Enabled = $false
        $revoke.Enabled = $false
        $code.Text = ''
        if ($process.ExitCode -ne 0) {
            [Windows.Forms.MessageBox]::Show($form, $state.Errors.GetAwaiter().GetResult(), 'PenBridge') | Out-Null
        }
    }
})
try {
    $timer.Start()
    [Windows.Forms.Application]::Run($form)
} finally {
    $timer.Dispose()
    if (!$process.HasExited) {
        $process.StandardInput.Close()
        if (!$process.WaitForExit(3000)) { $process.Kill(); $process.WaitForExit() }
    }
    $process.Dispose()
    $form.Dispose()
    $toolTip.Dispose()
    $menu.Dispose()
    $windowIcon.Dispose()
    $closePressedBitmap.Dispose()
    $closeHoverBitmap.Dispose()
    $closeBitmap.Dispose()
    $logoBitmap.Dispose()
    $fonts.Dispose()
}
