# TubeArchivist Proxy PowerShell Script
# Simple HTTP proxy that forwards requests to TubeArchivist with proper headers

param(
    [int]$Port = 8080
)

Add-Type -AssemblyName System.Net.Http

$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://*:$Port/")

try {
    $listener.Start()
    Write-Host "TubeArchivist proxy started on port $Port"
    Write-Host "Forwarding to: http://172.18.9.33:8000"
    Write-Host "Press Ctrl+C to stop"

    while ($listener.IsListening) {
        $context = $listener.GetContext()
        $request = $context.Request
        $response = $context.Response
        
        try {
            # Build target URL
            $targetUrl = "http://172.18.9.33:8000" + $request.Url.PathAndQuery
            
            Write-Host "[$($request.HttpMethod)] $targetUrl"
            
            # Create HTTP client
            $client = New-Object System.Net.Http.HttpClient
            $client.Timeout = [TimeSpan]::FromSeconds(30)
            
            # Create request message
            $requestMessage = New-Object System.Net.Http.HttpRequestMessage
            
            # Set HTTP method properly
            switch ($request.HttpMethod.ToUpper()) {
                "GET" { $requestMessage.Method = [System.Net.Http.HttpMethod]::Get }
                "POST" { $requestMessage.Method = [System.Net.Http.HttpMethod]::Post }
                "PUT" { $requestMessage.Method = [System.Net.Http.HttpMethod]::Put }
                "DELETE" { $requestMessage.Method = [System.Net.Http.HttpMethod]::Delete }
                default { $requestMessage.Method = [System.Net.Http.HttpMethod]::Get }
            }
            
            $requestMessage.RequestUri = $targetUrl
            
            # Add required headers
            $requestMessage.Headers.Add("Host", "macro-nas.local:8000")
            $requestMessage.Headers.Add("Authorization", "Token 0f254b2e37a4df47b00e9bb851e47bce05c5b65f")
            
            # Copy request body if present
            if ($request.HasEntityBody) {
                $body = New-Object System.IO.StreamReader($request.InputStream)
                $bodyText = $body.ReadToEnd()
                $requestMessage.Content = New-Object System.Net.Http.StringContent($bodyText, [System.Text.Encoding]::UTF8, "application/json")
            }
            
            # Send request
            $task = $client.SendAsync($requestMessage)
            $httpResponse = $task.Result
            
            # Set response status
            $response.StatusCode = [int]$httpResponse.StatusCode
            
            # Copy response headers
            foreach ($header in $httpResponse.Headers) {
                if ($header.Key -ne "Transfer-Encoding") {
                    $response.Headers.Add($header.Key, [string]::Join(",", $header.Value))
                }
            }
            
            # Copy content headers
            if ($httpResponse.Content.Headers) {
                foreach ($header in $httpResponse.Content.Headers) {
                    if ($header.Key -ne "Transfer-Encoding") {
                        $response.Headers.Add($header.Key, [string]::Join(",", $header.Value))
                    }
                }
            }
            
            # Copy response body
            $responseBody = $httpResponse.Content.ReadAsByteArrayAsync().Result
            $response.OutputStream.Write($responseBody, 0, $responseBody.Length)
            
            Write-Host "Response: $($httpResponse.StatusCode)"
            
        }
        catch {
            Write-Host "Error: $_"
            $response.StatusCode = 500
            $errorBytes = [System.Text.Encoding]::UTF8.GetBytes("Proxy error: $_")
            $response.OutputStream.Write($errorBytes, 0, $errorBytes.Length)
        }
        finally {
            $response.Close()
            if ($client) { $client.Dispose() }
        }
    }
}
finally {
    $listener.Stop()
    Write-Host "Proxy stopped"
}