package main

import "fmt"

var initialized int

func init() { initialized = 7 }

func main() {
    result := make(chan int)
    go func() { result <- initialized }()
    fmt.Println(<-result)
}
