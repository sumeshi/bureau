// Build-time adapter for the upstream CLIs. Keep their UTC and flag formatters.
using System;
using System.IO;
using System.Runtime.Serialization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.Json.Serialization.Metadata;

namespace Bureau;

internal static class BureauJson
{
    private static readonly JsonSerializerOptions Options = new()
    {
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        Converters = { new Formatter<Guid>(id => id.ToString("N")), new EnumNames() },
        TypeInfoResolver = new DefaultJsonTypeInfoResolver
        {
            Modifiers = { ConfigureContract }
        }
    };

    private static void ConfigureContract(JsonTypeInfo info)
    {
        foreach (var property in info.Properties)
            if (property.AttributeProvider?.IsDefined(typeof(IgnoreDataMemberAttribute), true) == true)
                property.ShouldSerialize = (_, _) => false;

        // Jump lists store several kinds of shell bags and link blocks in each
        // collection. Preserve their concrete fields and upstream type labels.
        var type = info.Type;
        if (!type.IsAbstract || type.Namespace is not ("ExtensionBlocks" or "Lnk.ExtraData"))
            return;

        var types = new JsonPolymorphismOptions { TypeDiscriminatorPropertyName = "__type" };
        foreach (var child in type.Assembly.GetExportedTypes())
            if (!child.IsAbstract && type.IsAssignableFrom(child))
                types.DerivedTypes.Add(new JsonDerivedType(child, $"{child.FullName}, {child.Assembly.GetName().Name}"));
        info.PolymorphismOptions = types;
    }

    private sealed class EnumNames : JsonConverterFactory
    {
        public override bool CanConvert(Type type) =>
            type.IsEnum && !type.IsDefined(typeof(FlagsAttribute), false);

        public override JsonConverter CreateConverter(Type type, JsonSerializerOptions options) =>
            new JsonStringEnumConverter().CreateConverter(type, options);
    }

    private sealed class Formatter<T> : JsonConverter<T>
    {
        private readonly Func<T, string> format;
        internal Formatter(Func<T, string> format) => this.format = format;

        public override void Write(Utf8JsonWriter writer, T value, JsonSerializerOptions options) =>
            writer.WriteStringValue(format(value));

        public override T Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) =>
            throw new NotSupportedException("Output converter only.");
    }

    internal static void Format<T>(Func<T, string> format) =>
        Options.Converters.Insert(0, new Formatter<T>(format));

    internal static void IncludeNulls() =>
        Options.DefaultIgnoreCondition = JsonIgnoreCondition.Never;

    internal static string ToJson(this object value) => JsonSerializer.Serialize(value, Options);

    internal static string Dump(this object value) =>
        JsonSerializer.Serialize(value, new JsonSerializerOptions(Options) { WriteIndented = true });

    internal static bool IsNullOrEmpty(this string value) => string.IsNullOrEmpty(value);
    internal static bool IsEmpty(this string value) => string.IsNullOrEmpty(value);

    internal static void PrintDump(this object value) => Console.WriteLine(value.Dump());

    internal static string ReadAllText(this string path) => File.ReadAllText(path);

    internal static byte[] ReadFully(this Stream input)
    {
        using var buffer = new MemoryStream();
        input.CopyTo(buffer);
        return buffer.ToArray();
    }

    internal static string ToXml(this object value)
    {
        using var buffer = new MemoryStream();
        new DataContractSerializer(value.GetType()).WriteObject(buffer, value);
        return Encoding.UTF8.GetString(buffer.ToArray());
    }
}
